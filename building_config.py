"""
Production Building Configuration for Real Deployment
4 Elevators, 21 Floors, 1000 People Building
"""

import json
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Any
from enum import Enum

class BuildingType(Enum):
    OFFICE = "office"
    RESIDENTIAL = "residential"
    MIXED_USE = "mixed_use"
    HOSPITAL = "hospital"
    HOTEL = "hotel"

@dataclass
class BuildingConfiguration:
    """Production configuration for the elevator system"""

    # Building specifications
    building_name: str = "Corporate Office Tower"
    building_type: BuildingType = BuildingType.OFFICE
    num_floors: int = 21  # Ground (0) + 20 floors
    num_elevators: int = 4
    total_occupancy: int = 1000

    # Floor specifications
    floor_heights: List[float] = None  # meters per floor, None = use default
    floor_names: List[str] = None  # Custom floor names if needed
    restricted_floors: List[int] = None  # Floors requiring special access

    # Elevator specifications
    elevator_capacity: int = 8  # passengers per elevator
    max_speed: float = 2.0  # m/s
    acceleration: float = 1.1  # m/s²
    door_open_time: float = 2.5  # seconds
    door_close_time: float = 3.0  # seconds
    door_hold_base_time: float = 5.0  # seconds

    # Performance targets
    target_avg_wait_time: float = 30.0  # seconds
    target_max_wait_time: float = 120.0  # seconds
    target_service_level: float = 0.95  # 95% of calls served within target

    # Traffic patterns (work hours)
    work_start_time: float = 8.0  # 8:00 AM
    work_end_time: float = 17.5  # 5:30 PM
    lunch_start_time: float = 12.0  # 12:00 PM
    lunch_end_time: float = 13.0  # 1:00 PM

    # Algorithm configuration
    scheduling_algorithm: str = "optimal"  # optimal, ml_enhanced, traffic_aware
    enable_machine_learning: bool = True
    enable_predictive_maintenance: bool = True
    enable_energy_optimization: bool = True

    # Safety and operational limits
    max_wait_before_timeout: float = 300.0  # 5 minutes
    emergency_override_enabled: bool = True
    maintenance_mode_floors: List[int] = None

    # Monitoring and logging
    enable_real_time_monitoring: bool = True
    enable_performance_logging: bool = True
    enable_passenger_counting: bool = True
    log_level: str = "INFO"  # DEBUG, INFO, WARNING, ERROR

    # Building-specific customizations
    express_zones: Dict[str, List[int]] = None  # Express elevator zones
    shuttle_service: Dict[str, Any] = None  # Shuttle between floor groups
    weekend_operation_mode: str = "reduced"  # normal, reduced, maintenance

    def __post_init__(self):
        """Initialize default values after creation"""
        if self.floor_heights is None:
            self.floor_heights = [3.8] * self.num_floors  # Standard 3.8m per floor

        if self.floor_names is None:
            self.floor_names = []
            self.floor_names.append("Ground Floor")
            self.floor_names.extend([f"Floor {i}" for i in range(1, self.num_floors)])

        if self.restricted_floors is None:
            self.restricted_floors = [20]  # Executive floor

        if self.maintenance_mode_floors is None:
            self.maintenance_mode_floors = []

        if self.express_zones is None:
            self.express_zones = {
                "low_zone": list(range(0, 8)),    # Floors 0-7
                "mid_zone": list(range(8, 15)),   # Floors 8-14
                "high_zone": list(range(15, 21)), # Floors 15-20
            }

        if self.shuttle_service is None:
            self.shuttle_service = {
                "enabled": False,
                "shuttle_floors": [0, 10, 20],  # Express stops
                "operating_hours": [7, 19]      # 7 AM to 7 PM
            }

class ProductionElevatorSystem:
    """Production-ready elevator system with full configuration"""

    def __init__(self, config: BuildingConfiguration):
        self.config = config
        self.system_status = "INITIALIZING"
        self.last_config_update = None

        # Import here to avoid circular imports
        from elevator_system import Elevator, ElevatorTimings
        from optimal_dispatcher import OptimalElevatorDispatcher
        # from ml_dispatcher import MLEnhancedDispatcher
        from traffic_generator import TrafficGenerator

        # Configure elevator timings based on building config
        ElevatorTimings.DOOR_OPEN_TIME = config.door_open_time
        ElevatorTimings.DOOR_CLOSE_TIME = config.door_close_time
        ElevatorTimings.DOOR_HOLD_BASE_TIME = config.door_hold_base_time
        ElevatorTimings.MAX_SPEED = config.max_speed
        ElevatorTimings.ACCELERATION = config.acceleration
        ElevatorTimings.MAX_CAPACITY = config.elevator_capacity

        # Initialize elevators
        self.elevators = []
        for i in range(config.num_elevators):
            elevator = Elevator(i, initial_floor=0)
            elevator.capacity = config.elevator_capacity
            self.elevators.append(elevator)

        # Initialize traffic generator with building-specific parameters
        self.traffic_generator = TrafficGenerator(
            num_floors=config.num_floors,
            building_capacity=config.total_occupancy
        )

        # Initialize dispatcher based on configuration
        self.dispatcher = self._create_dispatcher()

        # Initialize monitoring systems
        self.performance_monitor = ProductionPerformanceMonitor(config)
        self.safety_monitor = SafetyMonitor(config)

        self.system_status = "OPERATIONAL"

    def _create_dispatcher(self):
        """Create the appropriate dispatcher based on configuration"""
        if self.config.scheduling_algorithm == "optimal":
            from optimal_dispatcher import OptimalElevatorDispatcher
            return OptimalElevatorDispatcher(
                self.elevators,
                enable_learning=self.config.enable_machine_learning
            )
        elif self.config.scheduling_algorithm == "ml_enhanced":
            # Use optimal dispatcher as fallback for ml_enhanced
            from optimal_dispatcher import OptimalElevatorDispatcher
            return OptimalElevatorDispatcher(
                self.elevators,
                enable_learning=self.config.enable_machine_learning
            )
        elif self.config.scheduling_algorithm == "traffic_aware":
            # Use optimal dispatcher as fallback for traffic_aware
            from optimal_dispatcher import OptimalElevatorDispatcher
            return OptimalElevatorDispatcher(self.elevators)
        else:
            # Default to optimal dispatcher
            from optimal_dispatcher import OptimalElevatorDispatcher
            return OptimalElevatorDispatcher(
                self.elevators,
                enable_learning=self.config.enable_machine_learning
            )

    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return {
            "system_status": self.system_status,
            "building_name": self.config.building_name,
            "elevators": [
                {
                    "id": elev.id,
                    "current_floor": elev.current_floor,
                    "state": elev.state.value,
                    "direction": elev.direction,
                    "passengers": len(elev.passengers),
                    "capacity": elev.capacity,
                    "load_factor": elev.get_load_factor()
                }
                for elev in self.elevators
            ],
            "performance_metrics": self.performance_monitor.get_current_metrics(),
            "safety_status": self.safety_monitor.get_safety_status(),
            "configuration": {
                "algorithm": self.config.scheduling_algorithm,
                "ml_enabled": self.config.enable_machine_learning,
                "monitoring_enabled": self.config.enable_real_time_monitoring
            }
        }

    def update_configuration(self, new_config: BuildingConfiguration):
        """Update system configuration during runtime"""
        import time

        # Validate configuration changes
        if new_config.num_elevators != self.config.num_elevators:
            raise ValueError("Cannot change number of elevators during runtime")

        if new_config.num_floors != self.config.num_floors:
            raise ValueError("Cannot change number of floors during runtime")

        # Update configuration
        old_config = self.config
        self.config = new_config
        self.last_config_update = time.time()

        # Apply configuration changes
        self._apply_configuration_changes(old_config, new_config)

        return True

    def _apply_configuration_changes(self, old_config, new_config):
        """Apply configuration changes to running system"""
        # Update elevator parameters
        for elevator in self.elevators:
            elevator.capacity = new_config.elevator_capacity

        # Recreate dispatcher if algorithm changed
        if old_config.scheduling_algorithm != new_config.scheduling_algorithm:
            self.dispatcher = self._create_dispatcher()

        # Update monitoring systems
        self.performance_monitor.update_config(new_config)
        self.safety_monitor.update_config(new_config)

class ProductionPerformanceMonitor:
    """Production performance monitoring system"""

    def __init__(self, config: BuildingConfiguration):
        self.config = config
        self.metrics = {
            "total_calls": 0,
            "completed_calls": 0,
            "abandoned_calls": 0,
            "avg_wait_time": 0.0,
            "max_wait_time": 0.0,
            "service_level": 0.0,
            "system_utilization": 0.0,
            "energy_consumption": 0.0
        }
        self.alert_thresholds = {
            "avg_wait_time": config.target_avg_wait_time * 2,  # Alert if 2x target
            "max_wait_time": config.target_max_wait_time,
            "service_level": config.target_service_level * 0.8,  # Alert if below 80% of target
            "abandonment_rate": 0.05  # Alert if >5% abandonment
        }

    def update_metrics(self, call, wait_time, service_time):
        """Update performance metrics with new call data"""
        self.metrics["total_calls"] += 1
        self.metrics["completed_calls"] += 1

        # Update wait time metrics
        self.metrics["max_wait_time"] = max(self.metrics["max_wait_time"], wait_time)

        # Calculate rolling average wait time
        total_calls = self.metrics["completed_calls"]
        current_avg = self.metrics["avg_wait_time"]
        self.metrics["avg_wait_time"] = (current_avg * (total_calls - 1) + wait_time) / total_calls

        # Update service level (calls served within target time)
        calls_within_target = sum(1 for _ in range(int(total_calls))
                                if wait_time <= self.config.target_avg_wait_time)
        self.metrics["service_level"] = calls_within_target / total_calls

    def get_current_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics"""
        return self.metrics.copy()

    def check_alerts(self) -> List[Dict[str, Any]]:
        """Check for performance alerts"""
        alerts = []

        for metric, threshold in self.alert_thresholds.items():
            if metric in self.metrics:
                value = self.metrics[metric]

                # Different alert conditions based on metric type
                if metric in ["avg_wait_time", "max_wait_time"] and value > threshold:
                    alerts.append({
                        "type": "PERFORMANCE_WARNING",
                        "metric": metric,
                        "current_value": value,
                        "threshold": threshold,
                        "message": f"{metric} ({value:.2f}s) exceeds threshold ({threshold:.2f}s)"
                    })
                elif metric == "service_level" and value < threshold:
                    alerts.append({
                        "type": "SERVICE_DEGRADATION",
                        "metric": metric,
                        "current_value": value,
                        "threshold": threshold,
                        "message": f"Service level ({value:.2%}) below acceptable threshold ({threshold:.2%})"
                    })

        return alerts

    def update_config(self, new_config: BuildingConfiguration):
        """Update monitoring configuration"""
        self.config = new_config
        self.alert_thresholds.update({
            "avg_wait_time": new_config.target_avg_wait_time * 2,
            "max_wait_time": new_config.target_max_wait_time,
            "service_level": new_config.target_service_level * 0.8,
        })

class SafetyMonitor:
    """Production safety monitoring system"""

    def __init__(self, config: BuildingConfiguration):
        self.config = config
        self.safety_status = "NORMAL"
        self.emergency_mode = False
        self.maintenance_elevators = set()

    def get_safety_status(self) -> Dict[str, Any]:
        """Get current safety status"""
        return {
            "status": self.safety_status,
            "emergency_mode": self.emergency_mode,
            "maintenance_elevators": list(self.maintenance_elevators),
            "last_safety_check": "2025-01-01T00:00:00Z"  # Would be real timestamp
        }

    def trigger_emergency_mode(self, reason: str):
        """Trigger emergency operation mode"""
        self.emergency_mode = True
        self.safety_status = "EMERGENCY"
        # In real system, would implement emergency protocols

    def clear_emergency_mode(self):
        """Clear emergency mode"""
        self.emergency_mode = False
        self.safety_status = "NORMAL"

    def set_elevator_maintenance(self, elevator_id: int, maintenance: bool):
        """Set elevator maintenance status"""
        if maintenance:
            self.maintenance_elevators.add(elevator_id)
        else:
            self.maintenance_elevators.discard(elevator_id)

    def update_config(self, new_config: BuildingConfiguration):
        """Update safety monitoring configuration"""
        self.config = new_config

def create_default_config() -> BuildingConfiguration:
    """Create default configuration for a standard office building"""
    return BuildingConfiguration()

def create_custom_config(
    building_name: str,
    building_type: str = "office",
    num_floors: int = 21,
    num_elevators: int = 4,
    total_occupancy: int = 1000,
    **kwargs
) -> BuildingConfiguration:
    """Create custom configuration"""

    building_type_enum = BuildingType.OFFICE
    if building_type.lower() == "residential":
        building_type_enum = BuildingType.RESIDENTIAL
    elif building_type.lower() == "mixed_use":
        building_type_enum = BuildingType.MIXED_USE
    elif building_type.lower() == "hospital":
        building_type_enum = BuildingType.HOSPITAL
    elif building_type.lower() == "hotel":
        building_type_enum = BuildingType.HOTEL

    return BuildingConfiguration(
        building_name=building_name,
        building_type=building_type_enum,
        num_floors=num_floors,
        num_elevators=num_elevators,
        total_occupancy=total_occupancy,
        **kwargs
    )

def save_configuration(config: BuildingConfiguration, filepath: str):
    """Save configuration to JSON file"""
    config_dict = asdict(config)
    config_dict['building_type'] = config.building_type.value

    with open(filepath, 'w') as f:
        json.dump(config_dict, f, indent=2)

def load_configuration(filepath: str) -> BuildingConfiguration:
    """Load configuration from JSON file"""
    with open(filepath, 'r') as f:
        config_dict = json.load(f)

    # Convert building type back to enum
    if 'building_type' in config_dict:
        config_dict['building_type'] = BuildingType(config_dict['building_type'])

    return BuildingConfiguration(**config_dict)

if __name__ == "__main__":
    # Test configuration system
    print("=== Production Building Configuration Test ===")

    # Create default configuration
    config = create_default_config()
    print(f"Default config created for: {config.building_name}")
    print(f"Building type: {config.building_type.value}")
    print(f"Elevators: {config.num_elevators}, Floors: {config.num_floors}")
    print(f"Capacity: {config.total_occupancy} people")
    print(f"Algorithm: {config.scheduling_algorithm}")
    print(f"Target avg wait time: {config.target_avg_wait_time}s")

    # Test custom configuration
    custom_config = create_custom_config(
        building_name="Tech Campus Tower A",
        building_type="office",
        num_floors=21,
        num_elevators=4,
        total_occupancy=1000,
        target_avg_wait_time=25.0,
        enable_machine_learning=True,
        enable_energy_optimization=True
    )

    print(f"\nCustom config created for: {custom_config.building_name}")

    # Test save/load
    save_configuration(custom_config, "building_config.json")
    loaded_config = load_configuration("building_config.json")

    print(f"Config saved and loaded successfully")
    print(f"Loaded config name: {loaded_config.building_name}")

    # Test production system initialization
    print("\nInitializing production elevator system...")
    system = ProductionElevatorSystem(custom_config)

    status = system.get_system_status()
    print(f"System status: {status['system_status']}")
    print(f"Number of elevators: {len(status['elevators'])}")

    print("\nProduction configuration system implemented successfully!")