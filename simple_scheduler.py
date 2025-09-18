"""
Simple Elevator Scheduler
Working base class for elevator scheduling
"""

from typing import List
from elevator_system import Elevator, ElevatorCall

class ElevatorScheduler:
    """Base class for elevator scheduling algorithms"""

    def __init__(self, elevators: List[Elevator]):
        self.elevators = elevators

    def assign_call(self, call: ElevatorCall, current_time: float) -> int:
        """Assign a call to an elevator. Return elevator ID."""
        # Simple nearest-car algorithm
        best_elevator = 0
        best_distance = float('inf')

        for elevator in self.elevators:
            distance = abs(elevator.current_floor - call.origin_floor)

            # Prefer elevators going in same direction
            if call.direction == elevator.direction:
                distance *= 0.5

            # Prefer less loaded elevators
            load_factor = len(elevator.passengers) / elevator.capacity
            distance *= (1 + load_factor)

            if distance < best_distance:
                best_distance = distance
                best_elevator = elevator.id

        return best_elevator