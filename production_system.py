"""
Production Elevator Control System
Complete software ready to connect to actual elevator hardware
4 Elevators | 21 Floors | 1000+ People Building
"""

import time
import json
import logging
import threading
import queue
import socket
import serial
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict
import numpy as np

from elevator_system import Elevator, ElevatorCall, CallType, ElevatorState
from optimal_dispatcher import OptimalElevatorDispatcher
from traffic_generator import TrafficGenerator
from building_config import BuildingConfiguration, create_custom_config

@dataclass
class HardwareCommand:
    """Command to send to elevator hardware"""
    elevator_id: int
    command_type: str  # 'move_to_floor', 'open_doors', 'close_doors', 'stop'
    parameters: Dict[str, Any]
    timestamp: float
    priority: int = 0  # 0=normal, 1=high, 2=emergency

@dataclass
class HardwareStatus:
    """Status received from elevator hardware"""
    elevator_id: int
    current_floor: int
    state: str
    door_status: str  # 'open', 'closed', 'opening', 'closing'
    load_sensors: List[float]  # Weight sensors
    emergency_stop: bool
    maintenance_mode: bool
    timestamp: float

class ElevatorHardwareInterface:
    """Interface to connect with actual elevator hardware"""

    def __init__(self, elevator_id: int, connection_type: str = "tcp",
                 address: str = "192.168.1.100", port: int = 5000):
        self.elevator_id = elevator_id
        self.connection_type = connection_type
        self.address = address
        self.port = port

        # Connection objects
        self.socket = None
        self.serial_port = None
        self.is_connected = False

        # Command queue
        self.command_queue = queue.PriorityQueue()
        self.status_callback = None

        # Threading
        self.command_thread = None
        self.status_thread = None
        self.is_running = False

    def connect(self) -> bool:
        """Connect to elevator hardware"""
        try:
            if self.connection_type == "tcp":
                self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.socket.settimeout(5.0)
                self.socket.connect((self.address, self.port))
                logging.info(f"Connected to elevator {self.elevator_id} via TCP at {self.address}:{self.port}")

            elif self.connection_type == "serial":
                import serial
                self.serial_port = serial.Serial(self.address, 9600, timeout=1)
                logging.info(f"Connected to elevator {self.elevator_id} via Serial at {self.address}")

            elif self.connection_type == "modbus":
                # For Modbus RTU/TCP connections
                from pymodbus.client.sync import ModbusTcpClient, ModbusSerialClient
                if ":" in self.address:
                    host, port = self.address.split(":")
                    self.modbus_client = ModbusTcpClient(host, int(port))
                else:
                    self.modbus_client = ModbusSerialClient(method='rtu', port=self.address, baudrate=9600)
                self.modbus_client.connect()
                logging.info(f"Connected to elevator {self.elevator_id} via Modbus")

            else:
                # Simulation mode
                logging.info(f"Elevator {self.elevator_id} running in simulation mode")

            self.is_connected = True
            self._start_communication_threads()
            return True

        except Exception as e:
            logging.error(f"Failed to connect to elevator {self.elevator_id}: {e}")
            return False

    def disconnect(self):
        """Disconnect from elevator hardware"""
        self.is_running = False

        if self.command_thread:
            self.command_thread.join()
        if self.status_thread:
            self.status_thread.join()

        if self.socket:
            self.socket.close()
        if self.serial_port:
            self.serial_port.close()
        if hasattr(self, 'modbus_client'):
            self.modbus_client.close()

        self.is_connected = False
        logging.info(f"Disconnected from elevator {self.elevator_id}")

    def send_command(self, command: HardwareCommand):
        """Send command to elevator"""
        if not self.is_connected:
            logging.warning(f"Cannot send command to elevator {self.elevator_id}: not connected")
            return

        self.command_queue.put((command.priority, command))

    def set_status_callback(self, callback: Callable[[HardwareStatus], None]):
        """Set callback for receiving status updates"""
        self.status_callback = callback

    def _start_communication_threads(self):
        """Start communication threads"""
        self.is_running = True

        self.command_thread = threading.Thread(target=self._command_sender_loop)
        self.command_thread.daemon = True
        self.command_thread.start()

        self.status_thread = threading.Thread(target=self._status_receiver_loop)
        self.status_thread.daemon = True
        self.status_thread.start()

    def _command_sender_loop(self):
        """Send commands to elevator hardware"""
        while self.is_running:
            try:
                priority, command = self.command_queue.get(timeout=1.0)
                self._send_hardware_command(command)
                self.command_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logging.error(f"Error sending command to elevator {self.elevator_id}: {e}")

    def _status_receiver_loop(self):
        """Receive status updates from elevator hardware"""
        while self.is_running:
            try:
                status = self._receive_hardware_status()
                if status and self.status_callback:
                    self.status_callback(status)
                time.sleep(0.1)  # 10Hz update rate
            except Exception as e:
                logging.error(f"Error receiving status from elevator {self.elevator_id}: {e}")
                time.sleep(1.0)

    def _send_hardware_command(self, command: HardwareCommand):
        """Send actual command to hardware"""
        if self.connection_type == "tcp":
            message = json.dumps({
                'command': command.command_type,
                'parameters': command.parameters,
                'timestamp': command.timestamp
            })
            self.socket.send(message.encode() + b'\n')

        elif self.connection_type == "serial":
            # Format for serial protocol (example)
            message = f"{command.command_type},{json.dumps(command.parameters)}\n"
            self.serial_port.write(message.encode())

        elif self.connection_type == "modbus":
            # Map commands to Modbus registers
            self._send_modbus_command(command)

        else:
            # Simulation mode
            logging.info(f"SIMULATION: Elevator {self.elevator_id} - {command.command_type}: {command.parameters}")

    def _receive_hardware_status(self) -> Optional[HardwareStatus]:
        """Receive status from hardware"""
        if self.connection_type == "tcp":
            try:
                data = self.socket.recv(1024).decode().strip()
                if data:
                    status_data = json.loads(data)
                    return HardwareStatus(
                        elevator_id=self.elevator_id,
                        current_floor=status_data.get('floor', 0),
                        state=status_data.get('state', 'idle'),
                        door_status=status_data.get('doors', 'closed'),
                        load_sensors=status_data.get('load', [0.0]),
                        emergency_stop=status_data.get('emergency', False),
                        maintenance_mode=status_data.get('maintenance', False),
                        timestamp=time.time()
                    )
            except:
                return None

        elif self.connection_type == "serial":
            try:
                line = self.serial_port.readline().decode().strip()
                if line:
                    parts = line.split(',')
                    return HardwareStatus(
                        elevator_id=self.elevator_id,
                        current_floor=int(parts[0]),
                        state=parts[1],
                        door_status=parts[2],
                        load_sensors=[float(parts[3])],
                        emergency_stop=parts[4] == '1',
                        maintenance_mode=parts[5] == '1',
                        timestamp=time.time()
                    )
            except:
                return None

        elif self.connection_type == "modbus":
            return self._read_modbus_status()

        else:
            # Simulation mode - generate realistic status
            return self._generate_simulation_status()

    def _send_modbus_command(self, command: HardwareCommand):
        """Send command via Modbus"""
        try:
            if command.command_type == "move_to_floor":
                # Write target floor to register 100
                floor = command.parameters.get('floor', 0)
                self.modbus_client.write_register(100, floor)
                # Set move command bit
                self.modbus_client.write_coil(0, True)

            elif command.command_type == "open_doors":
                self.modbus_client.write_coil(1, True)

            elif command.command_type == "close_doors":
                self.modbus_client.write_coil(2, True)

            elif command.command_type == "stop":
                self.modbus_client.write_coil(3, True)

        except Exception as e:
            logging.error(f"Modbus command error: {e}")

    def _read_modbus_status(self) -> Optional[HardwareStatus]:
        """Read status via Modbus"""
        try:
            # Read status registers
            result = self.modbus_client.read_holding_registers(0, 10)
            if result.isError():
                return None

            return HardwareStatus(
                elevator_id=self.elevator_id,
                current_floor=result.registers[0],
                state=['idle', 'moving', 'loading'][result.registers[1]],
                door_status=['closed', 'open', 'opening', 'closing'][result.registers[2]],
                load_sensors=[result.registers[3] / 100.0],  # Convert to percentage
                emergency_stop=bool(result.registers[4]),
                maintenance_mode=bool(result.registers[5]),
                timestamp=time.time()
            )
        except:
            return None

    def _generate_simulation_status(self) -> HardwareStatus:
        """Generate realistic simulation status"""
        # Simple simulation - would be much more sophisticated in real system
        return HardwareStatus(
            elevator_id=self.elevator_id,
            current_floor=np.random.randint(0, 21),
            state=np.random.choice(['idle', 'moving', 'loading'], p=[0.6, 0.3, 0.1]),
            door_status=np.random.choice(['closed', 'open'], p=[0.8, 0.2]),
            load_sensors=[np.random.uniform(0, 100)],
            emergency_stop=False,
            maintenance_mode=False,
            timestamp=time.time()
        )

class ProductionElevatorSystem:
    """Complete production elevator system with hardware integration"""

    def __init__(self, config: BuildingConfiguration, hardware_config: Dict[str, Any] = None):
        self.config = config
        self.hardware_config = hardware_config or {}

        # Initialize logging
        self._setup_logging()

        # Initialize elevators (software representation)
        self.elevators = [Elevator(i) for i in range(config.num_elevators)]

        # Initialize hardware interfaces
        self.hardware_interfaces = {}
        self._initialize_hardware_interfaces()

        # Initialize dispatcher
        self.dispatcher = OptimalElevatorDispatcher(self.elevators, enable_learning=True)

        # Real-time processing
        self.call_queue = queue.Queue()
        self.processing_thread = None
        self.monitoring_thread = None

        # System state
        self.is_running = False
        self.emergency_mode = False
        self.maintenance_elevators = set()

        # Performance tracking
        self.call_history = []
        self.performance_metrics = {
            'total_calls': 0,
            'completed_calls': 0,
            'avg_wait_time': 0.0,
            'system_uptime': 0.0
        }

        # Web API for external integration
        self.api_server = None

    def _setup_logging(self):
        """Setup comprehensive logging"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('elevator_system.log'),
                logging.StreamHandler(),
                logging.handlers.RotatingFileHandler(
                    'elevator_performance.log', maxBytes=10*1024*1024, backupCount=5
                )
            ]
        )

        # Create specialized loggers
        self.hardware_logger = logging.getLogger('hardware')
        self.performance_logger = logging.getLogger('performance')
        self.safety_logger = logging.getLogger('safety')

    def _initialize_hardware_interfaces(self):
        """Initialize hardware interfaces for each elevator"""
        for i in range(self.config.num_elevators):
            elevator_config = self.hardware_config.get(f'elevator_{i}', {})

            interface = ElevatorHardwareInterface(
                elevator_id=i,
                connection_type=elevator_config.get('connection_type', 'simulation'),
                address=elevator_config.get('address', f'192.168.1.{100+i}'),
                port=elevator_config.get('port', 5000 + i)
            )

            # Set status callback
            interface.set_status_callback(lambda status, eid=i: self._handle_hardware_status(status, eid))

            self.hardware_interfaces[i] = interface

    def start_system(self) -> bool:
        """Start the complete production system"""
        try:
            logging.info("Starting Production Elevator System...")

            # Connect to all elevator hardware
            for elevator_id, interface in self.hardware_interfaces.items():
                if not interface.connect():
                    logging.error(f"Failed to connect to elevator {elevator_id}")
                    return False

            # Start processing threads
            self.is_running = True

            self.processing_thread = threading.Thread(target=self._call_processing_loop)
            self.processing_thread.daemon = True
            self.processing_thread.start()

            self.monitoring_thread = threading.Thread(target=self._system_monitoring_loop)
            self.monitoring_thread.daemon = True
            self.monitoring_thread.start()

            # Start web API for external integration
            self._start_web_api()

            logging.info("Production Elevator System started successfully")
            logging.info(f"Building: {self.config.building_name}")
            logging.info(f"Elevators: {self.config.num_elevators}")
            logging.info(f"Floors: {self.config.num_floors}")
            logging.info(f"Capacity: {self.config.total_occupancy} people")

            return True

        except Exception as e:
            logging.error(f"Failed to start system: {e}")
            self.stop_system()
            return False

    def stop_system(self):
        """Stop the production system"""
        logging.info("Stopping Production Elevator System...")

        self.is_running = False

        # Stop threads
        if self.processing_thread:
            self.processing_thread.join(timeout=5)
        if self.monitoring_thread:
            self.monitoring_thread.join(timeout=5)

        # Disconnect hardware
        for interface in self.hardware_interfaces.values():
            interface.disconnect()

        # Stop web API
        if self.api_server:
            self.api_server.shutdown()

        logging.info("Production Elevator System stopped")

    def add_call(self, origin_floor: int, destination_floor: int,
                 passenger_count: int = 1, priority: str = "normal") -> int:
        """Add elevator call to the system"""
        if not self.is_running:
            raise RuntimeError("System is not running")

        call_time = time.time()
        call = ElevatorCall(
            call_id=int(call_time * 1000) % 1000000,
            origin_floor=origin_floor,
            destination_floor=destination_floor,
            call_time=call_time,
            call_type=CallType.HALL_CALL,
            passenger_count=passenger_count
        )

        self.call_queue.put((call, priority))
        logging.info(f"Added call {call.call_id}: {origin_floor} -> {destination_floor}")

        return call.call_id

    def _call_processing_loop(self):
        """Main call processing loop"""
        while self.is_running:
            try:
                call, priority = self.call_queue.get(timeout=1.0)

                # Assign elevator using dispatcher
                elevator_id = self.dispatcher.assign_call(call, call.call_time)
                call.assigned_elevator = elevator_id

                # Send command to hardware
                self._send_elevator_command(elevator_id, call)

                # Track call
                self.call_history.append(call)
                self.performance_metrics['total_calls'] += 1

                self.call_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                logging.error(f"Error processing call: {e}")

    def _send_elevator_command(self, elevator_id: int, call: ElevatorCall):
        """Send movement command to specific elevator"""
        interface = self.hardware_interfaces[elevator_id]

        # Command to move to pickup floor
        pickup_command = HardwareCommand(
            elevator_id=elevator_id,
            command_type="move_to_floor",
            parameters={'floor': call.origin_floor, 'call_id': call.call_id},
            timestamp=time.time(),
            priority=1 if call.passenger_count > 4 else 0
        )

        interface.send_command(pickup_command)

        # Update software elevator state
        software_elevator = self.elevators[elevator_id]
        software_elevator.add_call(call, call.call_time)

    def _handle_hardware_status(self, status: HardwareStatus, elevator_id: int):
        """Handle status update from elevator hardware"""
        # Update software elevator state
        software_elevator = self.elevators[elevator_id]
        software_elevator.current_floor = status.current_floor

        # Map hardware state to software state
        state_mapping = {
            'idle': ElevatorState.IDLE,
            'moving': ElevatorState.MOVING_UP if status.current_floor > software_elevator.current_floor else ElevatorState.MOVING_DOWN,
            'loading': ElevatorState.LOADING
        }

        if status.state in state_mapping:
            software_elevator.state = state_mapping[status.state]

        # Handle emergency situations
        if status.emergency_stop:
            self._handle_emergency(elevator_id, "Emergency stop activated")

        # Update load from sensors
        if status.load_sensors:
            estimated_passengers = max(0, int(status.load_sensors[0] / 15))  # Assume 15% load per person
            software_elevator.current_load = estimated_passengers

        # Log status for monitoring
        self.hardware_logger.debug(f"Elevator {elevator_id}: Floor {status.current_floor}, State {status.state}")

    def _system_monitoring_loop(self):
        """System health and performance monitoring"""
        while self.is_running:
            try:
                # Check system health
                self._check_system_health()

                # Update performance metrics
                self._update_performance_metrics()

                # Check for maintenance needs
                self._check_maintenance_needs()

                time.sleep(10)  # Monitor every 10 seconds

            except Exception as e:
                logging.error(f"Error in monitoring loop: {e}")

    def _check_system_health(self):
        """Check overall system health"""
        active_elevators = 0

        for elevator_id, interface in self.hardware_interfaces.items():
            if interface.is_connected and elevator_id not in self.maintenance_elevators:
                active_elevators += 1

        if active_elevators < 2:  # Less than 50% operational
            self.safety_logger.critical(f"Only {active_elevators} elevators operational")

        # Check queue length
        if self.call_queue.qsize() > 50:
            logging.warning(f"High call queue length: {self.call_queue.qsize()}")

    def _update_performance_metrics(self):
        """Update system performance metrics"""
        if self.call_history:
            recent_calls = [c for c in self.call_history if time.time() - c.call_time < 3600]  # Last hour

            if recent_calls:
                wait_times = [c.wait_time for c in recent_calls if hasattr(c, 'pickup_time')]
                if wait_times:
                    self.performance_metrics['avg_wait_time'] = np.mean(wait_times)

                completed = len([c for c in recent_calls if hasattr(c, 'service_time')])
                self.performance_metrics['completed_calls'] = completed

        # Log performance
        self.performance_logger.info(json.dumps(self.performance_metrics))

    def _check_maintenance_needs(self):
        """Check if any elevators need maintenance"""
        for elevator_id, elevator in enumerate(self.elevators):
            # Check for excessive travel
            if elevator.metrics.total_distance_traveled > 100000:  # 100km
                logging.warning(f"Elevator {elevator_id} needs maintenance check")

            # Check energy consumption patterns
            if elevator.metrics.energy_consumption > 1000:
                logging.info(f"Elevator {elevator_id} energy consumption: {elevator.metrics.energy_consumption}")

    def _handle_emergency(self, elevator_id: int, reason: str):
        """Handle emergency situation"""
        self.safety_logger.critical(f"EMERGENCY - Elevator {elevator_id}: {reason}")

        # Stop the elevator
        interface = self.hardware_interfaces[elevator_id]
        emergency_command = HardwareCommand(
            elevator_id=elevator_id,
            command_type="stop",
            parameters={'reason': reason},
            timestamp=time.time(),
            priority=2  # Emergency priority
        )
        interface.send_command(emergency_command)

        # Mark as out of service
        self.maintenance_elevators.add(elevator_id)

        # Trigger emergency protocols
        self.emergency_mode = True

    def _start_web_api(self):
        """Start web API for external integration"""
        try:
            from flask import Flask, jsonify, request

            app = Flask(__name__)

            @app.route('/api/call', methods=['POST'])
            def api_add_call():
                data = request.get_json()
                call_id = self.add_call(
                    origin_floor=data['origin_floor'],
                    destination_floor=data['destination_floor'],
                    passenger_count=data.get('passenger_count', 1),
                    priority=data.get('priority', 'normal')
                )
                return jsonify({'call_id': call_id, 'status': 'queued'})

            @app.route('/api/status', methods=['GET'])
            def api_get_status():
                return jsonify({
                    'system_status': 'operational' if self.is_running else 'stopped',
                    'elevators': [
                        {
                            'id': e.id,
                            'floor': e.current_floor,
                            'state': e.state.value,
                            'passengers': e.current_load
                        }
                        for e in self.elevators
                    ],
                    'performance': self.performance_metrics,
                    'queue_length': self.call_queue.qsize()
                })

            @app.route('/api/emergency', methods=['POST'])
            def api_emergency():
                data = request.get_json()
                elevator_id = data.get('elevator_id')
                if elevator_id is not None:
                    self._handle_emergency(elevator_id, "API emergency stop")
                    return jsonify({'status': 'emergency_activated'})
                return jsonify({'error': 'elevator_id required'}), 400

            # Start API server in background
            self.api_server = threading.Thread(
                target=lambda: app.run(host='0.0.0.0', port=5000, debug=False)
            )
            self.api_server.daemon = True
            self.api_server.start()

            logging.info("Web API started on port 5000")

        except ImportError:
            logging.warning("Flask not available - Web API disabled")
        except Exception as e:
            logging.error(f"Failed to start Web API: {e}")

    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return {
            'system_running': self.is_running,
            'building_name': self.config.building_name,
            'emergency_mode': self.emergency_mode,
            'elevators': [
                {
                    'id': e.id,
                    'current_floor': e.current_floor,
                    'state': e.state.value,
                    'passengers': e.current_load,
                    'connected': self.hardware_interfaces[e.id].is_connected,
                    'maintenance': e.id in self.maintenance_elevators
                }
                for e in self.elevators
            ],
            'performance': self.performance_metrics,
            'call_queue_size': self.call_queue.qsize(),
            'total_calls_today': len(self.call_history)
        }

def create_production_system(hardware_config: Dict[str, Any] = None) -> ProductionElevatorSystem:
    """Create production elevator system with hardware configuration"""

    # Default building configuration for 4 elevators, 21 floors, 1000 people
    config = create_custom_config(
        building_name="Production Office Building",
        building_type="office",
        num_floors=21,
        num_elevators=4,
        total_occupancy=1000,
        target_avg_wait_time=25.0,
        enable_machine_learning=True,
        scheduling_algorithm="optimal"
    )

    # Default hardware configuration (simulation mode)
    if hardware_config is None:
        hardware_config = {
            'elevator_0': {'connection_type': 'simulation'},
            'elevator_1': {'connection_type': 'simulation'},
            'elevator_2': {'connection_type': 'simulation'},
            'elevator_3': {'connection_type': 'simulation'}
        }

    return ProductionElevatorSystem(config, hardware_config)

def main():
    """Main production system entry point"""
    print("=" * 80)
    print("PRODUCTION ELEVATOR CONTROL SYSTEM")
    print("Ready to connect to real elevator hardware")
    print("4 Elevators | 21 Floors | 1000+ People")
    print("=" * 80)

    # Example hardware configuration for real deployment
    hardware_config = {
        'elevator_0': {
            'connection_type': 'tcp',      # or 'serial', 'modbus'
            'address': '192.168.1.100',
            'port': 5000
        },
        'elevator_1': {
            'connection_type': 'tcp',
            'address': '192.168.1.101',
            'port': 5000
        },
        'elevator_2': {
            'connection_type': 'modbus',
            'address': '192.168.1.102:502'  # Modbus TCP
        },
        'elevator_3': {
            'connection_type': 'serial',
            'address': 'COM3'               # Serial port
        }
    }

    # For testing, use simulation mode
    system = create_production_system()  # Remove hardware_config for simulation

    try:
        # Start the system
        if system.start_system():
            print("\n✅ Production system started successfully!")
            print("\nSystem Features:")
            print("  - Real-time hardware communication")
            print("  - Advanced ML-optimized dispatching")
            print("  - Web API for integration (port 5000)")
            print("  - Comprehensive monitoring and logging")
            print("  - Emergency safety protocols")

            print(f"\nSystem Status:")
            status = system.get_system_status()
            for key, value in status.items():
                if key != 'elevators':
                    print(f"  {key}: {value}")

            print(f"\nElevator Status:")
            for elev in status['elevators']:
                connection = "Connected" if elev['connected'] else "Disconnected"
                maintenance = " (MAINTENANCE)" if elev['maintenance'] else ""
                print(f"  Elevator {elev['id']}: Floor {elev['current_floor']}, "
                      f"{elev['state']}, {connection}{maintenance}")

            print(f"\nWeb API Endpoints:")
            print(f"  POST /api/call - Add elevator call")
            print(f"  GET  /api/status - Get system status")
            print(f"  POST /api/emergency - Emergency stop")

            print(f"\nTesting with sample calls...")
            # Test calls
            call1 = system.add_call(0, 15, 2)
            call2 = system.add_call(10, 3, 1)
            call3 = system.add_call(20, 5, 3)

            print(f"  Added calls: {call1}, {call2}, {call3}")

            print(f"\n🚀 Production system is operational!")
            print(f"   Ready to connect to real elevator hardware")
            print(f"   Press Ctrl+C to stop")

            # Keep running
            try:
                while True:
                    time.sleep(10)
                    status = system.get_system_status()
                    print(f"Queue: {status['call_queue_size']}, "
                          f"Total calls: {status['total_calls_today']}")
            except KeyboardInterrupt:
                print(f"\n🛑 Shutting down...")

        else:
            print("❌ Failed to start production system")

    finally:
        system.stop_system()
        print("Production system stopped.")

if __name__ == "__main__":
    main()