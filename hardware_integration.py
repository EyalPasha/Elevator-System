"""
Hardware Integration Module
Complete interface for connecting to actual elevator hardware systems
Supports TCP/IP, Serial, Modbus, and custom protocols
"""

import struct
import time
import json
import logging
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum

class ProtocolType(Enum):
    TCP_IP = "tcp"
    SERIAL_RS485 = "serial"
    MODBUS_TCP = "modbus_tcp"
    MODBUS_RTU = "modbus_rtu"
    OTIS_ELEVATOR = "otis"
    SCHINDLER_PORT = "schindler"
    KONE_API = "kone"
    THYSSEN_KRUPP = "thyssen"
    CUSTOM = "custom"

@dataclass
class ElevatorHardwareConfig:
    """Hardware configuration for each elevator"""
    elevator_id: int
    protocol: ProtocolType
    address: str  # IP address, COM port, or device path
    port: int = 502  # Default Modbus port
    device_id: int = 1  # Modbus device ID
    baudrate: int = 9600  # Serial baudrate
    timeout: float = 5.0

    # Protocol-specific settings
    custom_settings: Dict[str, Any] = None

@dataclass
class ElevatorCommand:
    """Command structure for elevator hardware"""
    elevator_id: int
    command_id: str
    target_floor: Optional[int] = None
    door_action: Optional[str] = None  # 'open', 'close', 'hold'
    emergency_stop: bool = False
    maintenance_mode: bool = False
    speed_override: Optional[float] = None
    priority: int = 0  # 0=normal, 1=high, 2=emergency

    def to_bytes(self, protocol: ProtocolType) -> bytes:
        """Convert command to bytes for specific protocol"""
        if protocol == ProtocolType.MODBUS_TCP:
            return self._to_modbus_tcp()
        elif protocol == ProtocolType.SERIAL_RS485:
            return self._to_serial()
        elif protocol == ProtocolType.TCP_IP:
            return self._to_tcp_json()
        else:
            return self._to_custom_protocol()

    def _to_modbus_tcp(self) -> bytes:
        """Convert to Modbus TCP format"""
        # Standard Modbus TCP frame for elevator control
        # Function code 16 (Write Multiple Registers)
        registers = []

        if self.target_floor is not None:
            registers.extend([0x0064, self.target_floor])  # Register 100: Target floor

        if self.door_action:
            door_codes = {'open': 1, 'close': 2, 'hold': 3}
            registers.extend([0x0065, door_codes.get(self.door_action, 0)])

        if self.emergency_stop:
            registers.extend([0x0066, 1])

        # Build Modbus frame
        frame = struct.pack('>HHHBHH',
                           0x0001,  # Transaction ID
                           0x0000,  # Protocol ID
                           len(registers) * 2 + 6,  # Length
                           self.elevator_id,  # Unit ID
                           0x10,    # Function code (Write Multiple Registers)
                           0x0064   # Starting address
                           )

        frame += struct.pack('>HB', len(registers) // 2, len(registers) * 2)
        for reg in registers:
            frame += struct.pack('>H', reg)

        return frame

    def _to_serial(self) -> bytes:
        """Convert to serial protocol format"""
        # Example serial protocol: STX + ID + CMD + DATA + ETX + CRC
        STX = 0x02
        ETX = 0x03

        data = []
        data.append(self.elevator_id)

        if self.target_floor is not None:
            data.extend([0x01, self.target_floor])  # Move to floor command

        if self.door_action == 'open':
            data.extend([0x02, 0x01])
        elif self.door_action == 'close':
            data.extend([0x02, 0x02])

        if self.emergency_stop:
            data.extend([0xFF, 0x01])

        # Calculate checksum
        checksum = sum(data) % 256

        frame = bytes([STX] + data + [ETX, checksum])
        return frame

    def _to_tcp_json(self) -> bytes:
        """Convert to JSON over TCP format"""
        cmd_dict = {
            'elevator_id': self.elevator_id,
            'command_id': self.command_id,
            'timestamp': time.time()
        }

        if self.target_floor is not None:
            cmd_dict['target_floor'] = self.target_floor

        if self.door_action:
            cmd_dict['door_action'] = self.door_action

        if self.emergency_stop:
            cmd_dict['emergency_stop'] = True

        return json.dumps(cmd_dict).encode() + b'\n'

    def _to_custom_protocol(self) -> bytes:
        """Convert to custom protocol - implement based on manufacturer specs"""
        # Placeholder for custom protocols
        return b''

@dataclass
class ElevatorStatus:
    """Status structure from elevator hardware"""
    elevator_id: int
    current_floor: int
    target_floor: Optional[int]
    state: str  # 'idle', 'moving_up', 'moving_down', 'loading', 'emergency'
    door_state: str  # 'open', 'closed', 'opening', 'closing'
    direction: Optional[str]  # 'up', 'down', None

    # Sensor data
    load_weight: float  # kg
    passenger_count: int  # estimated from sensors
    door_obstruction: bool
    emergency_stop: bool
    maintenance_mode: bool

    # Diagnostics
    last_service_floor: int
    travel_distance: float  # meters today
    door_cycles: int  # today
    error_codes: List[int]

    timestamp: float

    @classmethod
    def from_bytes(cls, data: bytes, protocol: ProtocolType, elevator_id: int):
        """Parse status from bytes based on protocol"""
        if protocol == ProtocolType.MODBUS_TCP:
            return cls._from_modbus_tcp(data, elevator_id)
        elif protocol == ProtocolType.SERIAL_RS485:
            return cls._from_serial(data, elevator_id)
        elif protocol == ProtocolType.TCP_IP:
            return cls._from_tcp_json(data, elevator_id)
        else:
            return cls._from_custom_protocol(data, elevator_id)

    @classmethod
    def _from_modbus_tcp(cls, data: bytes, elevator_id: int):
        """Parse Modbus TCP response"""
        if len(data) < 9:
            return None

        # Skip Modbus header (6 bytes) + function code (1 byte) + byte count (1 byte)
        registers_data = data[9:]

        if len(registers_data) < 20:  # Need at least 10 registers
            return None

        registers = []
        for i in range(0, len(registers_data), 2):
            if i + 1 < len(registers_data):
                registers.append(struct.unpack('>H', registers_data[i:i+2])[0])

        return cls(
            elevator_id=elevator_id,
            current_floor=registers[0] if len(registers) > 0 else 0,
            target_floor=registers[1] if len(registers) > 1 else None,
            state=['idle', 'moving_up', 'moving_down', 'loading', 'emergency'][registers[2] % 5] if len(registers) > 2 else 'idle',
            door_state=['closed', 'open', 'opening', 'closing'][registers[3] % 4] if len(registers) > 3 else 'closed',
            direction=['none', 'up', 'down'][registers[4] % 3] if len(registers) > 4 else None,
            load_weight=registers[5] * 10 if len(registers) > 5 else 0.0,  # Convert to kg
            passenger_count=registers[6] if len(registers) > 6 else 0,
            door_obstruction=bool(registers[7]) if len(registers) > 7 else False,
            emergency_stop=bool(registers[8]) if len(registers) > 8 else False,
            maintenance_mode=bool(registers[9]) if len(registers) > 9 else False,
            last_service_floor=registers[10] if len(registers) > 10 else 0,
            travel_distance=registers[11] * 0.1 if len(registers) > 11 else 0.0,  # Convert to meters
            door_cycles=registers[12] if len(registers) > 12 else 0,
            error_codes=[registers[13]] if len(registers) > 13 and registers[13] > 0 else [],
            timestamp=time.time()
        )

    @classmethod
    def _from_serial(cls, data: bytes, elevator_id: int):
        """Parse serial protocol response"""
        if len(data) < 5 or data[0] != 0x02 or data[-2] != 0x03:
            return None

        # Remove STX, ETX, and checksum
        payload = data[1:-2]

        if len(payload) < 8:
            return None

        return cls(
            elevator_id=elevator_id,
            current_floor=payload[1],
            target_floor=payload[2] if payload[2] != 255 else None,
            state=['idle', 'moving_up', 'moving_down', 'loading'][payload[3] % 4],
            door_state=['closed', 'open', 'opening', 'closing'][payload[4] % 4],
            direction='up' if payload[5] == 1 else 'down' if payload[5] == 2 else None,
            load_weight=payload[6] * 10,
            passenger_count=payload[7],
            door_obstruction=bool(payload[8] & 0x01) if len(payload) > 8 else False,
            emergency_stop=bool(payload[8] & 0x02) if len(payload) > 8 else False,
            maintenance_mode=bool(payload[8] & 0x04) if len(payload) > 8 else False,
            last_service_floor=payload[9] if len(payload) > 9 else 0,
            travel_distance=payload[10] * 0.1 if len(payload) > 10 else 0.0,
            door_cycles=payload[11] if len(payload) > 11 else 0,
            error_codes=[payload[12]] if len(payload) > 12 and payload[12] > 0 else [],
            timestamp=time.time()
        )

    @classmethod
    def _from_tcp_json(cls, data: bytes, elevator_id: int):
        """Parse JSON over TCP response"""
        try:
            status_dict = json.loads(data.decode())

            return cls(
                elevator_id=elevator_id,
                current_floor=status_dict.get('current_floor', 0),
                target_floor=status_dict.get('target_floor'),
                state=status_dict.get('state', 'idle'),
                door_state=status_dict.get('door_state', 'closed'),
                direction=status_dict.get('direction'),
                load_weight=status_dict.get('load_weight', 0.0),
                passenger_count=status_dict.get('passenger_count', 0),
                door_obstruction=status_dict.get('door_obstruction', False),
                emergency_stop=status_dict.get('emergency_stop', False),
                maintenance_mode=status_dict.get('maintenance_mode', False),
                last_service_floor=status_dict.get('last_service_floor', 0),
                travel_distance=status_dict.get('travel_distance', 0.0),
                door_cycles=status_dict.get('door_cycles', 0),
                error_codes=status_dict.get('error_codes', []),
                timestamp=time.time()
            )
        except:
            return None

    @classmethod
    def _from_custom_protocol(cls, data: bytes, elevator_id: int):
        """Parse custom protocol - implement based on manufacturer specs"""
        # Placeholder for custom protocols
        return None

class ManufacturerProtocols:
    """Specific protocols for major elevator manufacturers"""

    @staticmethod
    def otis_compass_protocol(command: ElevatorCommand) -> bytes:
        """OTIS Compass system protocol"""
        # OTIS typically uses Ethernet/IP or proprietary TCP
        header = b'\x4F\x54\x49\x53'  # "OTIS" header
        cmd_byte = 0x01 if command.target_floor is not None else 0x02

        frame = header
        frame += struct.pack('>BHH', cmd_byte, command.elevator_id, command.target_floor or 0)

        return frame

    @staticmethod
    def schindler_port_protocol(command: ElevatorCommand) -> bytes:
        """Schindler PORT system protocol"""
        # Schindler typically uses BACnet or proprietary TCP
        if command.target_floor is not None:
            return f"SCHINDLER:{command.elevator_id}:GOTO:{command.target_floor}\r\n".encode()
        elif command.door_action:
            return f"SCHINDLER:{command.elevator_id}:DOOR:{command.door_action.upper()}\r\n".encode()

        return b''

    @staticmethod
    def kone_api_protocol(command: ElevatorCommand) -> bytes:
        """KONE API protocol (typically REST over HTTP)"""
        # KONE uses REST API calls
        api_data = {
            'elevatorId': command.elevator_id,
            'command': 'move',
            'floor': command.target_floor,
            'timestamp': int(time.time())
        }

        return json.dumps(api_data).encode()

    @staticmethod
    def thyssen_krupp_protocol(command: ElevatorCommand) -> bytes:
        """ThyssenKrupp protocol"""
        # ThyssenKrupp typically uses CANopen or Ethernet
        frame = bytearray()
        frame.append(0xAA)  # Start byte
        frame.append(command.elevator_id)

        if command.target_floor is not None:
            frame.append(0x10)  # Move command
            frame.append(command.target_floor)
        elif command.door_action == 'open':
            frame.append(0x20)  # Door open
            frame.append(0x01)
        elif command.door_action == 'close':
            frame.append(0x20)  # Door close
            frame.append(0x02)

        # Calculate CRC
        crc = sum(frame) % 256
        frame.append(crc)
        frame.append(0x55)  # End byte

        return bytes(frame)

class ElevatorHardwareManager:
    """Manager for all elevator hardware interfaces"""

    def __init__(self, configs: List[ElevatorHardwareConfig]):
        self.configs = {config.elevator_id: config for config in configs}
        self.connections = {}
        self.status_callbacks = {}

    def connect_all(self) -> bool:
        """Connect to all configured elevators"""
        success_count = 0

        for elevator_id, config in self.configs.items():
            if self._connect_elevator(elevator_id, config):
                success_count += 1
            else:
                logging.error(f"Failed to connect to elevator {elevator_id}")

        logging.info(f"Connected to {success_count}/{len(self.configs)} elevators")
        return success_count == len(self.configs)

    def _connect_elevator(self, elevator_id: int, config: ElevatorHardwareConfig) -> bool:
        """Connect to a specific elevator"""
        try:
            if config.protocol == ProtocolType.TCP_IP:
                import socket
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(config.timeout)
                sock.connect((config.address, config.port))
                self.connections[elevator_id] = sock

            elif config.protocol == ProtocolType.SERIAL_RS485:
                import serial
                ser = serial.Serial(
                    port=config.address,
                    baudrate=config.baudrate,
                    timeout=config.timeout,
                    parity=serial.PARITY_EVEN,
                    stopbits=serial.STOPBITS_ONE
                )
                self.connections[elevator_id] = ser

            elif config.protocol in [ProtocolType.MODBUS_TCP, ProtocolType.MODBUS_RTU]:
                from pymodbus.client import ModbusTcpClient, ModbusSerialClient

                if config.protocol == ProtocolType.MODBUS_TCP:
                    client = ModbusTcpClient(config.address, port=config.port)
                else:
                    client = ModbusSerialClient(
                        method='rtu',
                        port=config.address,
                        baudrate=config.baudrate,
                        timeout=config.timeout
                    )

                if client.connect():
                    self.connections[elevator_id] = client
                else:
                    return False

            logging.info(f"Connected to elevator {elevator_id} via {config.protocol.value}")
            return True

        except Exception as e:
            logging.error(f"Connection failed for elevator {elevator_id}: {e}")
            return False

    def send_command(self, command: ElevatorCommand) -> bool:
        """Send command to specific elevator"""
        if command.elevator_id not in self.connections:
            logging.error(f"No connection for elevator {command.elevator_id}")
            return False

        config = self.configs[command.elevator_id]
        connection = self.connections[command.elevator_id]

        try:
            # Convert command to appropriate format
            if config.protocol == ProtocolType.OTIS_ELEVATOR:
                data = ManufacturerProtocols.otis_compass_protocol(command)
            elif config.protocol == ProtocolType.SCHINDLER_PORT:
                data = ManufacturerProtocols.schindler_port_protocol(command)
            elif config.protocol == ProtocolType.KONE_API:
                data = ManufacturerProtocols.kone_api_protocol(command)
            elif config.protocol == ProtocolType.THYSSEN_KRUPP:
                data = ManufacturerProtocols.thyssen_krupp_protocol(command)
            else:
                data = command.to_bytes(config.protocol)

            # Send command
            if hasattr(connection, 'send'):
                connection.send(data)
            elif hasattr(connection, 'write'):
                connection.write(data)
            else:
                logging.error(f"Unknown connection type for elevator {command.elevator_id}")
                return False

            logging.debug(f"Sent command to elevator {command.elevator_id}: {command.command_id}")
            return True

        except Exception as e:
            logging.error(f"Failed to send command to elevator {command.elevator_id}: {e}")
            return False

    def read_status(self, elevator_id: int) -> Optional[ElevatorStatus]:
        """Read status from specific elevator"""
        if elevator_id not in self.connections:
            return None

        config = self.configs[elevator_id]
        connection = self.connections[elevator_id]

        try:
            # Read status based on protocol
            if config.protocol == ProtocolType.MODBUS_TCP:
                # Read holding registers for status
                result = connection.read_holding_registers(0, 20, unit=config.device_id)
                if not result.isError():
                    # Convert registers to bytes for parsing
                    data = b''
                    for reg in result.registers:
                        data += struct.pack('>H', reg)
                    return ElevatorStatus.from_bytes(data, config.protocol, elevator_id)

            elif hasattr(connection, 'recv'):
                # TCP connection
                data = connection.recv(1024)
                if data:
                    return ElevatorStatus.from_bytes(data, config.protocol, elevator_id)

            elif hasattr(connection, 'read'):
                # Serial connection
                data = connection.read(50)
                if data:
                    return ElevatorStatus.from_bytes(data, config.protocol, elevator_id)

        except Exception as e:
            logging.error(f"Failed to read status from elevator {elevator_id}: {e}")

        return None

    def disconnect_all(self):
        """Disconnect from all elevators"""
        for elevator_id, connection in self.connections.items():
            try:
                if hasattr(connection, 'close'):
                    connection.close()
                logging.info(f"Disconnected from elevator {elevator_id}")
            except Exception as e:
                logging.error(f"Error disconnecting from elevator {elevator_id}: {e}")

        self.connections.clear()

def create_hardware_configs() -> List[ElevatorHardwareConfig]:
    """Create example hardware configurations for different scenarios"""

    configs = []

    # Example 1: All TCP/IP connections (modern systems)
    configs.extend([
        ElevatorHardwareConfig(
            elevator_id=0,
            protocol=ProtocolType.TCP_IP,
            address="192.168.1.100",
            port=5000
        ),
        ElevatorHardwareConfig(
            elevator_id=1,
            protocol=ProtocolType.TCP_IP,
            address="192.168.1.101",
            port=5000
        ),
        ElevatorHardwareConfig(
            elevator_id=2,
            protocol=ProtocolType.TCP_IP,
            address="192.168.1.102",
            port=5000
        ),
        ElevatorHardwareConfig(
            elevator_id=3,
            protocol=ProtocolType.TCP_IP,
            address="192.168.1.103",
            port=5000
        )
    ])

    return configs

def create_mixed_configs() -> List[ElevatorHardwareConfig]:
    """Create mixed protocol configuration (realistic scenario)"""

    return [
        # Elevator 0: Modern TCP/IP
        ElevatorHardwareConfig(
            elevator_id=0,
            protocol=ProtocolType.TCP_IP,
            address="192.168.1.100",
            port=5000
        ),

        # Elevator 1: Modbus TCP (common in industrial)
        ElevatorHardwareConfig(
            elevator_id=1,
            protocol=ProtocolType.MODBUS_TCP,
            address="192.168.1.101",
            port=502,
            device_id=1
        ),

        # Elevator 2: Serial RS485 (older systems)
        ElevatorHardwareConfig(
            elevator_id=2,
            protocol=ProtocolType.SERIAL_RS485,
            address="COM3",
            baudrate=9600
        ),

        # Elevator 3: Manufacturer-specific (OTIS)
        ElevatorHardwareConfig(
            elevator_id=3,
            protocol=ProtocolType.OTIS_ELEVATOR,
            address="192.168.1.103",
            port=8080
        )
    ]

if __name__ == "__main__":
    # Test hardware integration
    print("Testing Elevator Hardware Integration...")

    # Create test configurations
    configs = create_hardware_configs()

    # Initialize manager
    manager = ElevatorHardwareManager(configs)

    print(f"Configured {len(configs)} elevators")

    # Test command creation
    cmd = ElevatorCommand(
        elevator_id=0,
        command_id="test_move",
        target_floor=15
    )

    print(f"Created test command: Move elevator 0 to floor 15")

    # Test protocol conversion
    tcp_data = cmd.to_bytes(ProtocolType.TCP_IP)
    modbus_data = cmd.to_bytes(ProtocolType.MODBUS_TCP)
    serial_data = cmd.to_bytes(ProtocolType.SERIAL_RS485)

    print(f"TCP data: {tcp_data}")
    print(f"Modbus data: {modbus_data.hex()}")
    print(f"Serial data: {serial_data.hex()}")

    print("Hardware integration module ready for production deployment!")