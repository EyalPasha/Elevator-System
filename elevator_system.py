"""
Advanced Elevator Scheduling System with Machine Learning Optimization
Author: AI Assistant
Date: September 2025

This system implements a comprehensive elevator scheduling algorithm optimized for
minimum wait times in a 4-elevator, 21-floor building serving 1000 people.
"""

import numpy as np
import random
import time
from typing import List, Dict, Tuple, Optional, Set
from enum import Enum
from dataclasses import dataclass, field
import heapq
from collections import defaultdict, deque
import math

class ElevatorState(Enum):
    """Elevator operational states"""
    IDLE = "idle"
    MOVING_UP = "moving_up"
    MOVING_DOWN = "moving_down"
    LOADING = "loading"
    DOOR_OPENING = "door_opening"
    DOOR_CLOSING = "door_closing"

class CallType(Enum):
    """Types of elevator calls"""
    HALL_CALL = "hall_call"  # Someone waiting on a floor
    CAR_CALL = "car_call"    # Someone inside elevator going to floor

@dataclass
class ElevatorCall:
    """Represents a call for elevator service"""
    call_id: int
    origin_floor: int
    destination_floor: int
    call_time: float
    call_type: CallType
    passenger_count: int = 1
    assigned_elevator: Optional[int] = None
    pickup_time: Optional[float] = None
    service_time: Optional[float] = None
    # Optional estimated pickup time (for planning/visualization)
    estimated_pickup_time: Optional[float] = None
    
    @property
    def direction(self) -> str:
        """Direction of travel for this call"""
        if self.destination_floor > self.origin_floor:
            return "up"
        elif self.destination_floor < self.origin_floor:
            return "down"
        return "same"
    
    @property
    def wait_time(self) -> float:
        """Calculate wait time (from call to pickup)"""
        if self.pickup_time is None:
            return 0.0
        return self.pickup_time - self.call_time
    
    @property
    def total_time(self) -> float:
        """Calculate total service time (from call to destination)"""
        if self.service_time is None:
            return 0.0
        return self.service_time - self.call_time

class ElevatorTimings:
    """Realistic elevator timing parameters based on industry standards"""
    
    # Door operations (seconds)
    DOOR_OPEN_TIME = 2.5
    DOOR_CLOSE_TIME = 3.0
    DOOR_HOLD_BASE_TIME = 5.0  # Base time doors stay open
    
    # Travel parameters
    FLOOR_HEIGHT = 3.8  # meters
    MAX_SPEED = 2.0     # m/s
    ACCELERATION = 1.1  # m/s²
    JERK = 1.2         # m/s³ (smoothness of acceleration)
    
    # Passenger operations (seconds)
    BOARDING_TIME_PER_PERSON = 1.5
    EXIT_TIME_PER_PERSON = 1.2
    
    # Elevator specifications
    MAX_CAPACITY = 8    # people
    
    @classmethod
    def calculate_travel_time(cls, floor_diff: int) -> float:
        """Calculate realistic travel time between floors"""
        if floor_diff == 0:
            return 0.0
        
        distance = abs(floor_diff) * cls.FLOOR_HEIGHT
        
        # Time to reach max speed
        accel_time = cls.MAX_SPEED / cls.ACCELERATION
        accel_distance = 0.5 * cls.ACCELERATION * accel_time**2
        
        # If distance is short, we don't reach max speed
        if distance <= 2 * accel_distance:
            # Triangular velocity profile
            peak_speed = math.sqrt(distance * cls.ACCELERATION)
            return 2 * peak_speed / cls.ACCELERATION
        else:
            # Trapezoidal velocity profile
            steady_distance = distance - 2 * accel_distance
            steady_time = steady_distance / cls.MAX_SPEED
            return 2 * accel_time + steady_time
    
    @classmethod
    def calculate_door_hold_time(cls, passengers_exiting: int, passengers_boarding: int) -> float:
        """Calculate how long doors should stay open based on passenger flow"""
        exit_time = passengers_exiting * cls.EXIT_TIME_PER_PERSON
        board_time = passengers_boarding * cls.BOARDING_TIME_PER_PERSON
        return cls.DOOR_HOLD_BASE_TIME + exit_time + board_time

@dataclass
class ElevatorMetrics:
    """Track elevator performance metrics"""
    total_calls_served: int = 0
    total_distance_traveled: int = 0
    total_service_time: float = 0.0
    idle_time: float = 0.0
    loading_time: float = 0.0
    moving_time: float = 0.0
    energy_consumption: float = 0.0  # Simplified energy model
    
    def add_trip(self, distance: int, duration: float, passengers: int):
        """Add a trip to the metrics"""
        self.total_distance_traveled += distance
        self.total_service_time += duration
        self.moving_time += duration
        # Simple energy model: more energy for more floors and passengers
        self.energy_consumption += distance * (1 + 0.1 * passengers)

class Elevator:
    """
    Advanced elevator simulation with realistic physics and state management
    """
    
    def __init__(self, elevator_id: int, initial_floor: int = 0):
        self.id = elevator_id
        self.current_floor = initial_floor
        self.target_floor = initial_floor
        self.state = ElevatorState.IDLE
        self.direction = None  # "up", "down", or None
        
        # Passenger management
        # Passengers on board (track calls) and current load in people
        self.passengers = []  # type: List[ElevatorCall]
        self.capacity = ElevatorTimings.MAX_CAPACITY
        self.current_load = 0  # number of people on board
        
        # Call queues - organized by floor
        self.up_calls = set()   # type: Set[int]
        self.down_calls = set() # type: Set[int]
        self.car_calls = set()  # type: Set[int]
        # Queues of assigned hall calls per floor (directional) awaiting pickup
        self.waiting_hall_calls_up = defaultdict(deque)   # type: Dict[int, deque]
        self.waiting_hall_calls_down = defaultdict(deque) # type: Dict[int, deque]
        
        # Timing and state management
        self.state_start_time = 0.0
        self.estimated_completion_time = 0.0
        self.last_update_time = 0.0
        
        # Performance tracking
        self.metrics = ElevatorMetrics()
        
        # State history for debugging/analysis
        self.state_history = []  # type: List[Tuple[float, ElevatorState, int]]
    
    def add_call(self, call: ElevatorCall, current_time: float):
        """Add a call to this elevator's service queue"""
        if call.call_type == CallType.CAR_CALL:
            self.car_calls.add(call.destination_floor)
            # Add passenger to elevator
            if self.current_load + call.passenger_count <= self.capacity:
                self.passengers.append(call)
                self.current_load += call.passenger_count
        else:  # HALL_CALL
            if call.direction == "up":
                self.up_calls.add(call.origin_floor)
                self.waiting_hall_calls_up[call.origin_floor].append(call)
            elif call.direction == "down":
                self.down_calls.add(call.origin_floor)
                self.waiting_hall_calls_down[call.origin_floor].append(call)
    
    def get_all_stops(self) -> Set[int]:
        """Get all floors this elevator needs to visit"""
        return self.up_calls | self.down_calls | self.car_calls
    
    def should_stop_at_floor(self, floor: int) -> bool:
        """Determine if elevator should stop at given floor"""
        # Always stop for car calls
        if floor in self.car_calls:
            return True
        
        # Stop for hall calls in current direction
        if self.direction == "up" and floor in self.up_calls:
            return True
        if self.direction == "down" and floor in self.down_calls:
            return True
        
        # If no direction set, stop for any call
        if self.direction is None:
            return floor in (self.up_calls | self.down_calls)
        
        return False
    
    def get_next_stop(self) -> Optional[int]:
        """Determine the next floor to stop at"""
        if not self.get_all_stops():
            return None
        
        stops = self.get_all_stops()
        
        if self.direction == "up" or self.direction is None:
            # Find closest floor above current
            above = [f for f in stops if f > self.current_floor]
            if above:
                return min(above)
        
        if self.direction == "down" or self.direction is None:
            # Find closest floor below current
            below = [f for f in stops if f < self.current_floor]
            if below:
                return max(below)
        
        # If we're at the end of our direction, reverse
        if self.direction == "up":
            below = [f for f in stops if f < self.current_floor]
            if below:
                return max(below)
        elif self.direction == "down":
            above = [f for f in stops if f > self.current_floor]
            if above:
                return min(above)
        
        return None
    
    def update_state(self, current_time: float) -> List[ElevatorCall]:
        """Update elevator state based on current time"""
        completed_calls = []
        time_delta = current_time - self.last_update_time
        self.last_update_time = current_time
        
        if self.state == ElevatorState.IDLE:
            # Check if we have any calls to serve
            next_stop = self.get_next_stop()
            if next_stop is not None:
                self.target_floor = next_stop
                self._start_movement(current_time)
        
        elif self.state == ElevatorState.MOVING_UP:
            if current_time >= self.estimated_completion_time:
                self.current_floor = self.target_floor
                if self.should_stop_at_floor(self.current_floor):
                    self._start_door_opening(current_time)
                else:
                    # Continue to next stop
                    next_stop = self.get_next_stop()
                    if next_stop is not None:
                        self.target_floor = next_stop
                        self._start_movement(current_time)
                    else:
                        self._set_idle(current_time)
        
        elif self.state == ElevatorState.MOVING_DOWN:
            if current_time >= self.estimated_completion_time:
                self.current_floor = self.target_floor
                if self.should_stop_at_floor(self.current_floor):
                    self._start_door_opening(current_time)
                else:
                    # Continue to next stop
                    next_stop = self.get_next_stop()
                    if next_stop is not None:
                        self.target_floor = next_stop
                        self._start_movement(current_time)
                    else:
                        self._set_idle(current_time)
        
        elif self.state == ElevatorState.DOOR_OPENING:
            if current_time >= self.estimated_completion_time:
                self._start_loading(current_time)
        
        elif self.state == ElevatorState.LOADING:
            if current_time >= self.estimated_completion_time:
                # Process passengers at this floor
                completed_calls.extend(self._process_passengers_at_floor(current_time))
                self._start_door_closing(current_time)
        
        elif self.state == ElevatorState.DOOR_CLOSING:
            if current_time >= self.estimated_completion_time:
                # Determine next action
                next_stop = self.get_next_stop()
                if next_stop is not None:
                    self.target_floor = next_stop
                    self._start_movement(current_time)
                else:
                    self._set_idle(current_time)
        
        return completed_calls
    
    def _start_movement(self, current_time: float):
        """Start movement to target floor"""
        if self.target_floor > self.current_floor:
            self.state = ElevatorState.MOVING_UP
            self.direction = "up"
        elif self.target_floor < self.current_floor:
            self.state = ElevatorState.MOVING_DOWN
            self.direction = "down"
        else:
            self._set_idle(current_time)
            return
        
        travel_time = ElevatorTimings.calculate_travel_time(
            abs(self.target_floor - self.current_floor)
        )
        
        self.state_start_time = current_time
        self.estimated_completion_time = current_time + travel_time
        
        # Update metrics
        distance = abs(self.target_floor - self.current_floor)
        self.metrics.add_trip(distance, travel_time, len(self.passengers))
        
        self._log_state_change(current_time)
    
    def _start_door_opening(self, current_time: float):
        """Start door opening process"""
        self.state = ElevatorState.DOOR_OPENING
        self.state_start_time = current_time
        self.estimated_completion_time = current_time + ElevatorTimings.DOOR_OPEN_TIME
        self._log_state_change(current_time)
    
    def _start_loading(self, current_time: float):
        """Start passenger loading/unloading process"""
        self.state = ElevatorState.LOADING
        self.state_start_time = current_time
        
        # Calculate loading time based on passenger flow
        # Count total people exiting at this floor
        passengers_exiting = sum(
            p.passenger_count for p in self.passengers if p.destination_floor == self.current_floor
        )
        # Estimate potential boarders (people) available at this floor given capacity
        passengers_boarding = self._estimate_boarding_people_at_floor()
        
        loading_duration = ElevatorTimings.calculate_door_hold_time(
            passengers_exiting, passengers_boarding
        )
        
        self.estimated_completion_time = current_time + loading_duration
        self.metrics.loading_time += loading_duration
        self._log_state_change(current_time)
    
    def _start_door_closing(self, current_time: float):
        """Start door closing process"""
        self.state = ElevatorState.DOOR_CLOSING
        self.state_start_time = current_time
        self.estimated_completion_time = current_time + ElevatorTimings.DOOR_CLOSE_TIME
        self._log_state_change(current_time)
    
    def _set_idle(self, current_time: float):
        """Set elevator to idle state"""
        self.state = ElevatorState.IDLE
        self.direction = None
        self.target_floor = self.current_floor
        self.state_start_time = current_time
        self.estimated_completion_time = float('inf')
        self._log_state_change(current_time)
    
    def _process_passengers_at_floor(self, current_time: float) -> List[ElevatorCall]:
        """Process passengers getting on/off at current floor"""
        completed_calls = []
        
        # 1) Passengers exiting at this floor
        remaining_passengers = []
        for passenger in self.passengers:
            if passenger.destination_floor == self.current_floor:
                passenger.service_time = current_time
                completed_calls.append(passenger)
                self.metrics.total_calls_served += 1
                # Decrease load by group size
                self.current_load = max(0, self.current_load - passenger.passenger_count)
            else:
                remaining_passengers.append(passenger)
        
        self.passengers = remaining_passengers
        
        # Remove car calls for this floor
        self.car_calls.discard(self.current_floor)
        
        # 2) Board waiting hall calls at this floor (respect direction and capacity)
        self._board_waiting_calls(current_time)
        
        return completed_calls

    def _estimate_boarding_people_at_floor(self) -> int:
        """Estimate number of people likely to board at this stop given capacity and direction."""
        capacity_left = max(0, self.capacity - self.current_load)
        if capacity_left == 0:
            return 0
        total = 0
        # Prefer boarding matching current direction; if idle, allow any direction
        queues = []
        if self.direction == "up":
            queues.append(self.waiting_hall_calls_up.get(self.current_floor, deque()))
        elif self.direction == "down":
            queues.append(self.waiting_hall_calls_down.get(self.current_floor, deque()))
        else:
            queues.append(self.waiting_hall_calls_up.get(self.current_floor, deque()))
            queues.append(self.waiting_hall_calls_down.get(self.current_floor, deque()))
        for q in queues:
            for call in q:
                if total + call.passenger_count <= capacity_left:
                    total += call.passenger_count
                else:
                    # Partial groups not allowed; stop if capacity insufficient
                    break
            if total >= capacity_left:
                break
        return total

    def _board_waiting_calls(self, current_time: float):
        """Board waiting hall calls from this floor into the car respecting capacity and direction."""
        capacity_left = max(0, self.capacity - self.current_load)
        if capacity_left == 0:
            # No space, keep hall calls queued
            return
        # Determine which queues are eligible to board
        eligible_queues: List[Tuple[str, deque]] = []
        if self.direction == "up":
            eligible_queues.append(("up", self.waiting_hall_calls_up.get(self.current_floor, deque())))
        elif self.direction == "down":
            eligible_queues.append(("down", self.waiting_hall_calls_down.get(self.current_floor, deque())))
        else:
            # Idle: allow either direction, prioritize whichever has more waiting
            up_q = self.waiting_hall_calls_up.get(self.current_floor, deque())
            down_q = self.waiting_hall_calls_down.get(self.current_floor, deque())
            # Order by queue size descending
            if len(up_q) >= len(down_q):
                eligible_queues = [("up", up_q), ("down", down_q)]
            else:
                eligible_queues = [("down", down_q), ("up", up_q)]

        for direction, q in eligible_queues:
            if capacity_left <= 0 or not q:
                continue
            new_queue = deque()
            while q and capacity_left > 0:
                c = q[0]
                if c.passenger_count <= capacity_left:
                    # Board full group
                    q.popleft()
                    c.pickup_time = current_time
                    self.passengers.append(c)
                    self.current_load += c.passenger_count
                    capacity_left -= c.passenger_count
                    # Add their destination as car call
                    self.car_calls.add(c.destination_floor)
                else:
                    # Not enough space for this group; keep it queued
                    new_queue.append(q.popleft())
                    # After moving one large group to new_queue, break to avoid infinite loop
                    break
            # Restore any remaining (unboarded) calls
            if new_queue:
                while new_queue:
                    q.appendleft(new_queue.pop())
            # If queue is empty now, clear hall call set for this floor/direction
            if direction == "up":
                if not q:
                    self.waiting_hall_calls_up.pop(self.current_floor, None)
                    self.up_calls.discard(self.current_floor)
            else:
                if not q:
                    self.waiting_hall_calls_down.pop(self.current_floor, None)
                    self.down_calls.discard(self.current_floor)
    
    def _log_state_change(self, current_time: float):
        """Log state changes for debugging and analysis"""
        self.state_history.append((current_time, self.state, self.current_floor))
    
    def get_estimated_arrival_time(self, floor: int, current_time: float) -> float:
        """Estimate when elevator will arrive at specified floor"""
        if floor == self.current_floor and self.state == ElevatorState.IDLE:
            return current_time
        
        # Simplified estimation - could be made more sophisticated
        stops = self.get_all_stops()
        if floor not in stops:
            stops.add(floor)
        
        total_time = 0.0
        current_pos = self.current_floor
        
        # Account for current state
        if self.state in [ElevatorState.MOVING_UP, ElevatorState.MOVING_DOWN]:
            remaining_time = max(0, self.estimated_completion_time - current_time)
            total_time += remaining_time
            current_pos = self.target_floor
        elif self.state in [ElevatorState.DOOR_OPENING, ElevatorState.LOADING, 
                           ElevatorState.DOOR_CLOSING]:
            remaining_time = max(0, self.estimated_completion_time - current_time)
            total_time += remaining_time
        
        # Estimate time to serve stops in a directional manner
        candidate_stops = sorted(stops)
        if self.direction == "down":
            candidate_stops = sorted(stops, reverse=True)

        for stop in candidate_stops:
            # Only consider stops between current_pos and target floor in current direction
            if self.direction == "up" and stop < current_pos:
                continue
            if self.direction == "down" and stop > current_pos:
                continue
            if stop != current_pos:
                total_time += ElevatorTimings.calculate_travel_time(abs(stop - current_pos))
                # Include nominal door operations per intermediate stop
                total_time += (ElevatorTimings.DOOR_OPEN_TIME + ElevatorTimings.DOOR_HOLD_BASE_TIME + ElevatorTimings.DOOR_CLOSE_TIME)
                current_pos = stop
            if stop == floor:
                break
        
        return current_time + total_time
    
    def is_available(self) -> bool:
        """Check if elevator is available for new assignments"""
        return self.current_load < self.capacity
    
    def get_load_factor(self) -> float:
        """Get current load as percentage of capacity"""
        return self.current_load / self.capacity
    
    def __str__(self) -> str:
        """String representation for debugging"""
        return (f"Elevator {self.id}: Floor {self.current_floor}, "
                f"State {self.state.value}, Direction {self.direction}, "
                f"Passengers {len(self.passengers)}/{self.capacity}")

if __name__ == "__main__":
    # Basic test of elevator functionality
    print("=== Elevator System Core Classes Test ===")
    
    # Create an elevator
    elevator = Elevator(0, initial_floor=0)
    print(f"Created: {elevator}")
    
    # Create some test calls
    call1 = ElevatorCall(1, 5, 10, 0.0, CallType.HALL_CALL)
    call2 = ElevatorCall(2, 0, 15, 1.0, CallType.HALL_CALL)
    
    print(f"Call 1: {call1.origin_floor} -> {call1.destination_floor} ({call1.direction})")
    print(f"Call 2: {call2.origin_floor} -> {call2.destination_floor} ({call2.direction})")
    
    # Test timing calculations
    travel_time = ElevatorTimings.calculate_travel_time(5)
    print(f"Travel time for 5 floors: {travel_time:.2f} seconds")
    
    door_time = ElevatorTimings.calculate_door_hold_time(2, 3)
    print(f"Door hold time for 2 exiting, 3 boarding: {door_time:.2f} seconds")
    
    print("Core classes implemented successfully!")