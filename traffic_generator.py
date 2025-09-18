"""
Traffic Pattern Simulation for Elevator System
Generates realistic passenger traffic patterns for different times of day
"""

import numpy as np
import random
from typing import List, Tuple, Dict
from dataclasses import dataclass
from enum import Enum
import math
from elevator_system import ElevatorCall, CallType

class TrafficPeriod(Enum):
    """Different traffic periods throughout the day"""
    MORNING_RUSH = "morning_rush"      # 7:00-9:30 AM
    MORNING_QUIET = "morning_quiet"    # 9:30-11:30 AM  
    LUNCH_PEAK = "lunch_peak"          # 11:30 AM-1:30 PM
    AFTERNOON_QUIET = "afternoon_quiet" # 1:30-4:30 PM
    EVENING_RUSH = "evening_rush"      # 4:30-7:00 PM
    EVENING_QUIET = "evening_quiet"    # 7:00 PM-7:00 AM
    NIGHT = "night"                    # 10:00 PM-6:00 AM

@dataclass
class TrafficPattern:
    """Defines traffic characteristics for a specific period"""
    period: TrafficPeriod
    calls_per_hour: int          # Average number of calls per hour
    floor_distribution: Dict[int, float]  # Probability distribution for floor origins
    destination_bias: Dict[str, float]    # Bias for destination selection
    inter_arrival_variance: float        # Variance in call timing
    group_size_prob: Dict[int, float]    # Probability of group sizes (1-4 people)
    
class TrafficGenerator:
    """
    Generates realistic elevator traffic patterns for a 1000-person building
    """
    
    def __init__(self, num_floors: int = 21, building_capacity: int = 1000):
        self.num_floors = num_floors
        self.building_capacity = building_capacity
        self.floors = list(range(num_floors))  # 0 (ground) to 20
        
        # Random number generators for reproducibility (initialize first)
        self.rng = np.random.RandomState(42)
        
        # Building characteristics
        self.floor_populations = self._calculate_floor_populations()
        self.employee_arrival_times = self._generate_employee_schedules()
        
        # Define traffic patterns for different periods
        self.traffic_patterns = self._create_traffic_patterns()
        
    def _create_traffic_patterns(self) -> Dict[TrafficPeriod, TrafficPattern]:
        """Create traffic patterns for different periods of the day"""
        patterns = {}
        
        # Morning Rush (7:00-9:30 AM) - Everyone coming to work
        patterns[TrafficPeriod.MORNING_RUSH] = TrafficPattern(
            period=TrafficPeriod.MORNING_RUSH,
            calls_per_hour=400,  # High traffic
            floor_distribution={0: 0.85, **{i: 0.15/(self.num_floors-1) for i in range(1, self.num_floors)}},
            destination_bias={"up": 0.9, "down": 0.05, "same": 0.05},
            inter_arrival_variance=0.3,
            group_size_prob={1: 0.7, 2: 0.2, 3: 0.08, 4: 0.02}
        )
        
        # Morning Quiet (9:30-11:30 AM) - Light traffic, mixed directions
        patterns[TrafficPeriod.MORNING_QUIET] = TrafficPattern(
            period=TrafficPeriod.MORNING_QUIET,
            calls_per_hour=60,
            floor_distribution={i: 1.0/self.num_floors for i in range(self.num_floors)},
            destination_bias={"up": 0.4, "down": 0.4, "same": 0.2},
            inter_arrival_variance=0.8,
            group_size_prob={1: 0.85, 2: 0.12, 3: 0.02, 4: 0.01}
        )
        
        # Lunch Peak (11:30 AM-1:30 PM) - Going to ground floor and back
        patterns[TrafficPeriod.LUNCH_PEAK] = TrafficPattern(
            period=TrafficPeriod.LUNCH_PEAK,
            calls_per_hour=200,
            floor_distribution={i: self.floor_populations[i]/sum(self.floor_populations.values()) 
                              for i in range(self.num_floors)},
            destination_bias={"down": 0.6, "up": 0.35, "same": 0.05},
            inter_arrival_variance=0.4,
            group_size_prob={1: 0.6, 2: 0.25, 3: 0.12, 4: 0.03}
        )
        
        # Afternoon Quiet (1:30-4:30 PM) - Lowest traffic
        patterns[TrafficPeriod.AFTERNOON_QUIET] = TrafficPattern(
            period=TrafficPeriod.AFTERNOON_QUIET,
            calls_per_hour=40,
            floor_distribution={i: 1.0/self.num_floors for i in range(self.num_floors)},
            destination_bias={"up": 0.45, "down": 0.45, "same": 0.1},
            inter_arrival_variance=1.0,
            group_size_prob={1: 0.9, 2: 0.08, 3: 0.015, 4: 0.005}
        )
        
        # Evening Rush (4:30-7:00 PM) - Everyone leaving
        patterns[TrafficPeriod.EVENING_RUSH] = TrafficPattern(
            period=TrafficPeriod.EVENING_RUSH,
            calls_per_hour=350,
            floor_distribution={i: self.floor_populations[i]/sum(self.floor_populations.values()) 
                              for i in range(self.num_floors)},
            destination_bias={"down": 0.85, "up": 0.1, "same": 0.05},
            inter_arrival_variance=0.4,
            group_size_prob={1: 0.75, 2: 0.18, 3: 0.05, 4: 0.02}
        )
        
        # Evening Quiet (7:00-10:00 PM) - Minimal traffic
        patterns[TrafficPeriod.EVENING_QUIET] = TrafficPattern(
            period=TrafficPeriod.EVENING_QUIET,
            calls_per_hour=20,
            floor_distribution={0: 0.3, **{i: 0.7/(self.num_floors-1) for i in range(1, self.num_floors)}},
            destination_bias={"up": 0.6, "down": 0.3, "same": 0.1},
            inter_arrival_variance=1.2,
            group_size_prob={1: 0.95, 2: 0.04, 3: 0.008, 4: 0.002}
        )
        
        # Night (10:00 PM-7:00 AM) - Minimal traffic, security/cleaning
        patterns[TrafficPeriod.NIGHT] = TrafficPattern(
            period=TrafficPeriod.NIGHT,
            calls_per_hour=5,
            floor_distribution={0: 0.4, **{i: 0.6/(self.num_floors-1) for i in range(1, self.num_floors)}},
            destination_bias={"up": 0.5, "down": 0.4, "same": 0.1},
            inter_arrival_variance=2.0,
            group_size_prob={1: 0.98, 2: 0.015, 3: 0.003, 4: 0.002}
        )
        
        return patterns
    
    def _calculate_floor_populations(self) -> Dict[int, int]:
        """Calculate how many people work on each floor"""
        # Ground floor has reception, security - fewer workers
        # Higher floors might have executive offices - fewer people
        # Middle floors have most workers
        
        populations = {}
        total_workers = self.building_capacity
        
        # Ground floor (lobby, reception)
        populations[0] = 20
        
        # Distribute remaining workers across floors 1-20
        remaining_workers = total_workers - populations[0]
        
        # Use a normal distribution centered around middle floors
        floor_weights = []
        for floor in range(1, self.num_floors):
            # Higher weight for middle floors (8-15)
            if 8 <= floor <= 15:
                weight = 1.2
            elif 5 <= floor <= 17:
                weight = 1.0
            else:
                weight = 0.7  # Top and bottom floors have fewer people
            floor_weights.append(weight)
        
        # Normalize weights and assign populations
        total_weight = sum(floor_weights)
        for i, floor in enumerate(range(1, self.num_floors)):
            populations[floor] = int(remaining_workers * floor_weights[i] / total_weight)
        
        # Adjust for rounding errors
        actual_total = sum(populations.values())
        populations[10] += total_workers - actual_total  # Add difference to middle floor
        
        return populations
    
    def _generate_employee_schedules(self) -> Dict[int, Tuple[float, float]]:
        """Generate arrival and departure times for employees"""
        schedules = {}
        
        for employee_id in range(self.building_capacity):
            # Most people arrive between 7:30-9:00 AM
            arrival_time = self.rng.normal(8.25 * 3600, 0.5 * 3600)  # 8:15 AM ± 30 min
            arrival_time = max(7 * 3600, min(10 * 3600, arrival_time))  # Clamp to 7-10 AM
            
            # Most people leave between 5:00-6:30 PM (8-9 hour work day)
            work_duration = self.rng.normal(8.5 * 3600, 0.5 * 3600)  # 8.5 ± 0.5 hours
            departure_time = arrival_time + work_duration
            departure_time = max(16 * 3600, min(20 * 3600, departure_time))  # Clamp to 4-8 PM
            
            schedules[employee_id] = (arrival_time, departure_time)
        
        return schedules
    
    def get_traffic_period(self, time_seconds: float) -> TrafficPeriod:
        """Determine traffic period based on time of day"""
        hour = (time_seconds % (24 * 3600)) / 3600
        
        if 7 <= hour < 9.5:
            return TrafficPeriod.MORNING_RUSH
        elif 9.5 <= hour < 11.5:
            return TrafficPeriod.MORNING_QUIET
        elif 11.5 <= hour < 13.5:
            return TrafficPeriod.LUNCH_PEAK
        elif 13.5 <= hour < 16.5:
            return TrafficPeriod.AFTERNOON_QUIET
        elif 16.5 <= hour < 19:
            return TrafficPeriod.EVENING_RUSH
        elif 19 <= hour < 22:
            return TrafficPeriod.EVENING_QUIET
        else:
            return TrafficPeriod.NIGHT
    
    def generate_calls_for_period(self, start_time: float, duration: float, 
                                period: TrafficPeriod = None) -> List[ElevatorCall]:
        """Generate elevator calls for a specific time period"""
        if period is None:
            period = self.get_traffic_period(start_time)
        
        pattern = self.traffic_patterns[period]
        
        # Calculate number of calls based on duration and rate
        expected_calls = int(pattern.calls_per_hour * duration / 3600)
        
        # Add some randomness
        actual_calls = max(0, int(self.rng.poisson(expected_calls)))
        
        calls = []
        call_id = int(start_time * 1000)  # Unique ID based on time
        
        for _ in range(actual_calls):
            # Generate call timing
            if pattern.inter_arrival_variance > 0:
                call_offset = self.rng.exponential(duration / actual_calls if actual_calls > 0 else duration)
            else:
                call_offset = self.rng.uniform(0, duration)
            
            call_time = start_time + min(call_offset, duration)
            
            # Generate origin floor based on pattern distribution
            origin_floor = self.rng.choice(
                list(pattern.floor_distribution.keys()),
                p=list(pattern.floor_distribution.values())
            )
            
            # Generate destination floor based on direction bias
            destination_floor = self._generate_destination(origin_floor, pattern.destination_bias)
            
            # Skip if origin equals destination
            if origin_floor == destination_floor:
                continue
            
            # Generate group size
            group_size = self.rng.choice(
                list(pattern.group_size_prob.keys()),
                p=list(pattern.group_size_prob.values())
            )
            
            # Create call
            call = ElevatorCall(
                call_id=call_id,
                origin_floor=origin_floor,
                destination_floor=destination_floor,
                call_time=call_time,
                call_type=CallType.HALL_CALL,
                passenger_count=group_size
            )
            
            calls.append(call)
            call_id += 1
        
        # Sort calls by time
        calls.sort(key=lambda c: c.call_time)
        return calls
    
    def _generate_destination(self, origin_floor: int, direction_bias: Dict[str, float]) -> int:
        """Generate destination floor based on origin and direction bias"""
        direction = self.rng.choice(
            list(direction_bias.keys()),
            p=list(direction_bias.values())
        )
        
        if direction == "up":
            possible_floors = [f for f in self.floors if f > origin_floor]
        elif direction == "down":
            possible_floors = [f for f in self.floors if f < origin_floor]
        else:  # "same" - random floor
            possible_floors = [f for f in self.floors if f != origin_floor]
        
        if not possible_floors:
            # Fallback to any floor except origin
            possible_floors = [f for f in self.floors if f != origin_floor]
        
        # Weight destinations based on floor popularity (more traffic to/from popular floors)
        weights = []
        for floor in possible_floors:
            # Ground floor is popular (entrance/exit)
            if floor == 0:
                weight = 2.0
            # Middle floors are popular (most workers)
            elif 8 <= floor <= 15:
                weight = 1.5
            else:
                weight = 1.0
            weights.append(weight)
        
        # Normalize weights
        total_weight = sum(weights)
        probabilities = [w / total_weight for w in weights]
        
        return self.rng.choice(possible_floors, p=probabilities)
    
    def generate_full_day_traffic(self, start_time: float = 0) -> List[ElevatorCall]:
        """Generate traffic for a full 24-hour day"""
        day_duration = 24 * 3600  # 24 hours in seconds
        all_calls = []
        
        # Define time periods for the day
        periods = [
            (7 * 3600, 2.5 * 3600, TrafficPeriod.MORNING_RUSH),      # 7:00-9:30
            (9.5 * 3600, 2 * 3600, TrafficPeriod.MORNING_QUIET),     # 9:30-11:30
            (11.5 * 3600, 2 * 3600, TrafficPeriod.LUNCH_PEAK),       # 11:30-13:30
            (13.5 * 3600, 3 * 3600, TrafficPeriod.AFTERNOON_QUIET),  # 13:30-16:30
            (16.5 * 3600, 2.5 * 3600, TrafficPeriod.EVENING_RUSH),   # 16:30-19:00
            (19 * 3600, 3 * 3600, TrafficPeriod.EVENING_QUIET),      # 19:00-22:00
            (22 * 3600, 9 * 3600, TrafficPeriod.NIGHT),              # 22:00-07:00
        ]
        
        for period_start, period_duration, period_type in periods:
            period_calls = self.generate_calls_for_period(
                start_time + period_start, period_duration, period_type
            )
            all_calls.extend(period_calls)
        
        # Add some random calls throughout the day for realism
        random_calls = self._generate_random_calls(start_time, day_duration)
        all_calls.extend(random_calls)
        
        # Sort all calls by time
        all_calls.sort(key=lambda c: c.call_time)
        
        # Add unique IDs
        for i, call in enumerate(all_calls):
            call.call_id = i + 1
        
        return all_calls
    
    def _generate_random_calls(self, start_time: float, duration: float) -> List[ElevatorCall]:
        """Generate random sporadic calls throughout the day"""
        # Small number of random calls for unexpected events
        random_call_count = self.rng.poisson(10)  # Average 10 random calls per day
        calls = []
        
        for i in range(random_call_count):
            call_time = start_time + self.rng.uniform(0, duration)
            origin_floor = self.rng.randint(0, self.num_floors)
            destination_floor = self.rng.randint(0, self.num_floors)
            
            while destination_floor == origin_floor:
                destination_floor = self.rng.randint(0, self.num_floors)
            
            call = ElevatorCall(
                call_id=10000 + i,  # High ID to distinguish from regular calls
                origin_floor=origin_floor,
                destination_floor=destination_floor,
                call_time=call_time,
                call_type=CallType.HALL_CALL,
                passenger_count=1
            )
            calls.append(call)
        
        return calls
    
    def get_traffic_statistics(self, calls: List[ElevatorCall]) -> Dict:
        """Analyze traffic statistics from generated calls"""
        if not calls:
            return {}
        
        stats = {
            'total_calls': len(calls),
            'calls_per_hour': {},
            'floor_popularity': {i: 0 for i in range(self.num_floors)},
            'direction_distribution': {'up': 0, 'down': 0},
            'group_sizes': {1: 0, 2: 0, 3: 0, 4: 0},
            'peak_hours': []
        }
        
        # Analyze calls by hour
        hours = {}
        for call in calls:
            hour = int((call.call_time % (24 * 3600)) / 3600)
            hours[hour] = hours.get(hour, 0) + 1
            
            # Floor popularity
            stats['floor_popularity'][call.origin_floor] += 1
            stats['floor_popularity'][call.destination_floor] += 1
            
            # Direction distribution
            if call.destination_floor > call.origin_floor:
                stats['direction_distribution']['up'] += 1
            else:
                stats['direction_distribution']['down'] += 1
            
            # Group sizes
            if call.passenger_count in stats['group_sizes']:
                stats['group_sizes'][call.passenger_count] += 1
        
        stats['calls_per_hour'] = hours
        
        # Find peak hours (top 3)
        sorted_hours = sorted(hours.items(), key=lambda x: x[1], reverse=True)
        stats['peak_hours'] = sorted_hours[:3]
        
        return stats

if __name__ == "__main__":
    # Test traffic generation
    print("=== Traffic Pattern Generation Test ===")
    
    generator = TrafficGenerator()
    
    # Test individual period generation
    print("\nTesting individual periods:")
    test_periods = [
        (7 * 3600, 1 * 3600, TrafficPeriod.MORNING_RUSH),
        (12 * 3600, 1 * 3600, TrafficPeriod.LUNCH_PEAK),
        (17 * 3600, 1 * 3600, TrafficPeriod.EVENING_RUSH),
    ]
    
    for start_time, duration, period in test_periods:
        calls = generator.generate_calls_for_period(start_time, duration, period)
        print(f"{period.value}: {len(calls)} calls generated")
        
        # Show sample calls
        for call in calls[:3]:
            print(f"  Call {call.call_id}: {call.origin_floor}->{call.destination_floor} "
                  f"at {call.call_time/3600:.2f}h, {call.passenger_count} people")
    
    # Test full day generation
    print("\nGenerating full day traffic...")
    full_day_calls = generator.generate_full_day_traffic()
    print(f"Total calls for 24 hours: {len(full_day_calls)}")
    
    # Analyze statistics
    stats = generator.get_traffic_statistics(full_day_calls)
    print(f"\nTraffic Statistics:")
    print(f"Total calls: {stats['total_calls']}")
    print(f"Peak hours: {stats['peak_hours']}")
    print(f"Direction distribution: {stats['direction_distribution']}")
    print(f"Most popular floors: {sorted(stats['floor_popularity'].items(), key=lambda x: x[1], reverse=True)[:5]}")
    
    print("\nTraffic generation implemented successfully!")