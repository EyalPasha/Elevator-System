"""
OptimalElevatorDispatcher - The Final Unified Algorithm
Combines the best aspects of all approaches into one explainable, high-performance algorithm
"""

import numpy as np
import math
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
from collections import defaultdict, deque
import json
import time

from elevator_system import Elevator, ElevatorCall, CallType, ElevatorState
from simple_scheduler import ElevatorScheduler
from traffic_generator import TrafficGenerator, TrafficPeriod
# from ml_dispatcher import SystemState

@dataclass
class DecisionFactor:
    """Represents a factor in the decision-making process"""
    name: str
    value: float
    weight: float
    explanation: str

class OptimalElevatorDispatcher(ElevatorScheduler):
    """
    The Ultimate Elevator Dispatcher Algorithm
    
    This algorithm combines:
    1. Classical scheduling principles (SCAN, LOOK)
    2. Traffic pattern awareness
    3. Machine learning insights
    4. Real-time optimization
    5. Predictive analysis
    
    All decisions are explainable and traceable.
    """
    
    def __init__(self, elevators: List[Elevator], enable_learning: bool = True):
        super().__init__(elevators)
        self.enable_learning = enable_learning
        
        # Traffic analysis components
        self.traffic_generator = TrafficGenerator()
        self.call_history = deque(maxlen=1000)
        self.performance_history = defaultdict(list)
        
        # Algorithm weights (learned over time)
        self.factor_weights = {
            'distance': 0.25,           # Physical distance to call
            'direction_match': 0.20,    # Direction alignment
            'load_balance': 0.15,       # Elevator load balancing
            'predicted_wait': 0.25,     # Predicted wait time
            'traffic_pattern': 0.10,    # Current traffic pattern adaptation
            'energy_efficiency': 0.05   # Energy optimization
        }
        
        # Dynamic adaptation parameters
        self.adaptation_rate = 0.01
        self.confidence_threshold = 0.8
        
        # Performance tracking
        self.total_decisions = 0
        self.successful_predictions = 0
        self.decision_log = []
        
        # Traffic pattern recognition
        self.current_traffic_period = TrafficPeriod.MORNING_QUIET
        self.traffic_intensity = 0.0
        self.direction_bias = {'up': 0.5, 'down': 0.5}
        
    def assign_call(self, call: ElevatorCall, current_time: float) -> int:
        """
        Assign call using the optimal algorithm with full explainability
        """
        # Update traffic context
        self._update_traffic_context(call, current_time)
        
        # Evaluate all elevators
        elevator_scores = {}
        decision_explanations = {}
        
        for elevator in self.elevators:
            score, factors = self._evaluate_elevator(elevator, call, current_time)
            elevator_scores[elevator.id] = score
            decision_explanations[elevator.id] = factors
        
        # Select best elevator
        best_elevator_id = max(elevator_scores.items(), key=lambda x: x[1])[0]
        
        # Log decision for analysis and learning
        decision_record = {
            'timestamp': current_time,
            'call': {
                'origin': call.origin_floor,
                'destination': call.destination_floor,
                'direction': call.direction,
                'passengers': call.passenger_count
            },
            'chosen_elevator': best_elevator_id,
            'scores': elevator_scores,
            'factors': decision_explanations[best_elevator_id],
            'traffic_context': {
                'period': self.current_traffic_period.value,
                'intensity': self.traffic_intensity,
                'direction_bias': self.direction_bias.copy()
            }
        }
        
        self.decision_log.append(decision_record)
        self.total_decisions += 1
        
        # Store for learning
        self.call_history.append((call, current_time, best_elevator_id))
        
        return best_elevator_id
    
    def _evaluate_elevator(self, elevator: Elevator, call: ElevatorCall, 
                          current_time: float) -> Tuple[float, List[DecisionFactor]]:
        """
        Evaluate an elevator for a call with detailed factor analysis
        """
        factors = []
        
        # 1. Distance Factor - closer is better
        distance = abs(elevator.current_floor - call.origin_floor)
        max_distance = 20  # Maximum possible distance
        distance_score = (max_distance - distance) / max_distance
        factors.append(DecisionFactor(
            'distance', distance_score, self.factor_weights['distance'],
            f"Elevator is {distance} floors away (closer is better)"
        ))
        
        # 2. Direction Match Factor - same direction is better
        direction_score = self._calculate_direction_score(elevator, call)
        factors.append(DecisionFactor(
            'direction_match', direction_score, self.factor_weights['direction_match'],
            f"Direction compatibility: {self._get_direction_explanation(elevator, call)}"
        ))
        
        # 3. Load Balance Factor - less loaded is better
        load_factor = elevator.get_load_factor()
        load_score = 1.0 - load_factor
        factors.append(DecisionFactor(
            'load_balance', load_score, self.factor_weights['load_balance'],
            f"Elevator load: {len(elevator.passengers)}/{elevator.capacity} passengers"
        ))
        
        # 4. Predicted Wait Time Factor - shorter wait is better
        predicted_wait = self._predict_wait_time(elevator, call, current_time)
        max_reasonable_wait = 300  # 5 minutes
        wait_score = max(0, (max_reasonable_wait - predicted_wait) / max_reasonable_wait)
        factors.append(DecisionFactor(
            'predicted_wait', wait_score, self.factor_weights['predicted_wait'],
            f"Predicted wait time: {predicted_wait:.1f} seconds"
        ))
        
        # 5. Traffic Pattern Factor - adapt to current patterns
        traffic_score = self._calculate_traffic_adaptation_score(elevator, call, current_time)
        factors.append(DecisionFactor(
            'traffic_pattern', traffic_score, self.factor_weights['traffic_pattern'],
            f"Traffic pattern adaptation for {self.current_traffic_period.value}"
        ))
        
        # 6. Energy Efficiency Factor - minimize energy consumption
        energy_score = self._calculate_energy_efficiency_score(elevator, call)
        factors.append(DecisionFactor(
            'energy_efficiency', energy_score, self.factor_weights['energy_efficiency'],
            f"Energy efficiency score based on distance and load"
        ))
        
        # Calculate weighted total score
        total_score = sum(factor.value * factor.weight for factor in factors)
        
        return total_score, factors
    
    def _calculate_direction_score(self, elevator: Elevator, call: ElevatorCall) -> float:
        """Calculate direction compatibility score"""
        if elevator.direction is None:
            return 0.8  # Idle elevator is quite good
        
        if elevator.direction == call.direction:
            # Same direction - check if elevator is heading towards the call
            if call.direction == 'up' and elevator.current_floor <= call.origin_floor:
                return 1.0  # Perfect - elevator going up and below call
            elif call.direction == 'down' and elevator.current_floor >= call.origin_floor:
                return 1.0  # Perfect - elevator going down and above call
            else:
                return 0.6  # Same direction but will need to reverse
        else:
            return 0.2  # Opposite direction
    
    def _get_direction_explanation(self, elevator: Elevator, call: ElevatorCall) -> str:
        """Get human-readable direction explanation"""
        if elevator.direction is None:
            return "Elevator idle (good availability)"
        elif elevator.direction == call.direction:
            return f"Both going {call.direction} (excellent match)"
        else:
            return f"Elevator going {elevator.direction}, call needs {call.direction} (poor match)"
    
    def _predict_wait_time(self, elevator: Elevator, call: ElevatorCall, current_time: float) -> float:
        """Predict wait time using advanced estimation"""
        # Use elevator's built-in estimation as base
        base_estimate = elevator.get_estimated_arrival_time(call.origin_floor, current_time) - current_time
        
        # Adjust based on traffic patterns
        traffic_multiplier = self._get_traffic_multiplier()
        
        # Adjust based on elevator utilization
        utilization_penalty = elevator.get_load_factor() * 10  # seconds
        
        # Adjust based on number of stops
        stops_penalty = len(elevator.get_all_stops()) * 5  # seconds per stop
        
        return base_estimate * traffic_multiplier + utilization_penalty + stops_penalty
    
    def _get_traffic_multiplier(self) -> float:
        """Get traffic multiplier based on current conditions"""
        if self.current_traffic_period in [TrafficPeriod.MORNING_RUSH, TrafficPeriod.EVENING_RUSH]:
            return 1.3  # 30% longer during rush
        elif self.current_traffic_period == TrafficPeriod.LUNCH_PEAK:
            return 1.15  # 15% longer during lunch
        else:
            return 1.0  # Normal times
    
    def _calculate_traffic_adaptation_score(self, elevator: Elevator, call: ElevatorCall, 
                                          current_time: float) -> float:
        """Calculate how well this assignment adapts to current traffic patterns"""
        score = 0.5  # Base score
        
        # During rush hours, prefer elevators that serve the main flow
        if self.current_traffic_period == TrafficPeriod.MORNING_RUSH:
            # Morning rush: people going up from ground floor
            if call.origin_floor == 0 and call.direction == 'up':
                if elevator.current_floor <= 5:  # Elevator near ground floor
                    score += 0.3
            
        elif self.current_traffic_period == TrafficPeriod.EVENING_RUSH:
            # Evening rush: people going down to ground floor
            if call.destination_floor == 0 and call.direction == 'down':
                if elevator.current_floor >= call.origin_floor - 3:  # Elevator near or above call
                    score += 0.3
        
        elif self.current_traffic_period == TrafficPeriod.LUNCH_PEAK:
            # Lunch: mixed traffic, prefer balanced positioning
            middle_floors = range(8, 15)
            if elevator.current_floor in middle_floors:
                score += 0.2
        
        # Prefer elevators that match the dominant direction
        dominant_direction = max(self.direction_bias.items(), key=lambda x: x[1])[0]
        if elevator.direction == dominant_direction or elevator.direction is None:
            score += 0.2
        
        return min(1.0, score)
    
    def _calculate_energy_efficiency_score(self, elevator: Elevator, call: ElevatorCall) -> float:
        """Calculate energy efficiency score"""
        # Energy is roughly proportional to distance * (load + 1)
        distance = abs(elevator.current_floor - call.origin_floor)
        current_load = len(elevator.passengers)
        
        # Normalize to 0-1 scale (higher is more efficient)
        energy_cost = distance * (1 + current_load * 0.1)
        max_energy_cost = 20 * (1 + 8 * 0.1)  # Maximum possible cost
        
        return 1.0 - (energy_cost / max_energy_cost)
    
    def _update_traffic_context(self, call: ElevatorCall, current_time: float):
        """Update traffic pattern understanding"""
        # Update current traffic period
        self.current_traffic_period = self.traffic_generator.get_traffic_period(current_time)
        
        # Calculate traffic intensity based on recent calls
        recent_calls = [c for c, t, _ in self.call_history if current_time - t < 600]  # Last 10 min
        self.traffic_intensity = len(recent_calls) / 10.0  # Calls per minute
        
        # Update direction bias
        recent_directions = [c.direction for c, t, _ in self.call_history if current_time - t < 300]
        if recent_directions:
            up_count = recent_directions.count('up')
            down_count = recent_directions.count('down')
            total = up_count + down_count
            if total > 0:
                self.direction_bias['up'] = up_count / total
                self.direction_bias['down'] = down_count / total
    
    def update_performance(self, call: ElevatorCall, actual_wait_time: float):
        """Update algorithm performance and adapt weights"""
        if not self.decision_log:
            return
        
        # Find the decision for this call
        call_decision = None
        for decision in reversed(self.decision_log[-10:]):  # Check last 10 decisions
            if (decision['call']['origin'] == call.origin_floor and 
                decision['call']['destination'] == call.destination_floor):
                call_decision = decision
                break
        
        if not call_decision:
            return
        
        # Evaluate prediction accuracy
        predicted_factors = call_decision['factors']
        predicted_wait = None
        for factor in predicted_factors:
            if factor.name == 'predicted_wait':
                # Reverse the score to get actual predicted time
                predicted_wait = 300 * (1 - factor.value)  # Approximate reversal
                break
        
        if predicted_wait is not None:
            prediction_error = abs(predicted_wait - actual_wait_time)
            if prediction_error < 30:  # Within 30 seconds
                self.successful_predictions += 1
        
        # Adapt weights based on performance
        if self.enable_learning:
            self._adapt_weights(call_decision, actual_wait_time)
        
        # Store performance metrics
        self.performance_history['wait_times'].append(actual_wait_time)
        self.performance_history['predictions'].append(predicted_wait or 0)
    
    def _adapt_weights(self, decision: Dict, actual_wait_time: float):
        """Adapt factor weights based on performance"""
        target_wait_time = 60  # Target 1 minute wait time
        performance_ratio = target_wait_time / max(actual_wait_time, 1)
        
        # If performance is better than target, increase weights of factors that scored high
        # If performance is worse, decrease weights of factors that scored high
        adaptation_strength = min(self.adaptation_rate, abs(1 - performance_ratio) * 0.1)
        
        for factor in decision['factors']:
            factor_name = factor.name
            factor_score = factor.value
            
            if performance_ratio > 1.2:  # Good performance
                # Increase weight of high-scoring factors
                if factor_score > 0.7:
                    self.factor_weights[factor_name] *= (1 + adaptation_strength)
            elif performance_ratio < 0.8:  # Poor performance
                # Decrease weight of high-scoring factors
                if factor_score > 0.7:
                    self.factor_weights[factor_name] *= (1 - adaptation_strength)
        
        # Normalize weights to sum to 1
        total_weight = sum(self.factor_weights.values())
        if total_weight > 0:
            for key in self.factor_weights:
                self.factor_weights[key] /= total_weight
    
    def explain_decision(self, call: ElevatorCall, current_time: float) -> Dict[str, Any]:
        """
        Provide detailed explanation of decision-making process
        """
        # Get the decision (without actually making it)
        explanation = {
            'call_details': {
                'origin_floor': call.origin_floor,
                'destination_floor': call.destination_floor,
                'direction': call.direction,
                'passengers': call.passenger_count
            },
            'context': {
                'traffic_period': self.current_traffic_period.value,
                'traffic_intensity': f"{self.traffic_intensity:.1f} calls/min",
                'direction_bias': self.direction_bias
            },
            'elevator_evaluations': {}
        }
        
        # Evaluate each elevator
        for elevator in self.elevators:
            score, factors = self._evaluate_elevator(elevator, call, current_time)
            
            explanation['elevator_evaluations'][elevator.id] = {
                'total_score': score,
                'current_state': {
                    'floor': elevator.current_floor,
                    'state': elevator.state.value,
                    'direction': elevator.direction,
                    'load': f"{len(elevator.passengers)}/{elevator.capacity}"
                },
                'factors': [
                    {
                        'name': f.name,
                        'score': f.value,
                        'weight': f.weight,
                        'weighted_contribution': f.value * f.weight,
                        'explanation': f.explanation
                    }
                    for f in factors
                ]
            }
        
        # Identify recommended elevator
        best_elevator_id = max(
            explanation['elevator_evaluations'].items(),
            key=lambda x: x[1]['total_score']
        )[0]
        
        explanation['recommendation'] = {
            'elevator_id': best_elevator_id,
            'reasoning': self._generate_reasoning(explanation, best_elevator_id)
        }
        
        return explanation
    
    def _generate_reasoning(self, explanation: Dict, chosen_elevator_id: int) -> str:
        """Generate human-readable reasoning for the decision"""
        chosen_eval = explanation['elevator_evaluations'][chosen_elevator_id]
        factors = chosen_eval['factors']
        
        # Find the most influential factors
        factors_by_contribution = sorted(factors, 
                                       key=lambda x: x['weighted_contribution'], 
                                       reverse=True)
        
        top_factors = factors_by_contribution[:3]
        
        reasoning = f"Elevator {chosen_elevator_id} was chosen because:\n"
        
        for i, factor in enumerate(top_factors, 1):
            reasoning += f"{i}. {factor['explanation']} "
            reasoning += f"(score: {factor['score']:.2f}, weight: {factor['weight']:.2f})\n"
        
        # Add context
        context = explanation['context']
        reasoning += f"\nContext: During {context['traffic_period']}, "
        reasoning += f"traffic intensity is {context['traffic_intensity']}, "
        reasoning += f"with {context['direction_bias']['up']:.0%} up calls and "
        reasoning += f"{context['direction_bias']['down']:.0%} down calls."
        
        return reasoning
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive performance summary"""
        prediction_accuracy = (self.successful_predictions / max(self.total_decisions, 1) * 100
                              if self.total_decisions > 0 else 0)
        
        avg_wait_time = (sum(self.performance_history['wait_times']) / 
                        len(self.performance_history['wait_times'])
                        if self.performance_history['wait_times'] else 0)
        
        return {
            'total_decisions': self.total_decisions,
            'prediction_accuracy': f"{prediction_accuracy:.1f}%",
            'average_wait_time': f"{avg_wait_time:.1f} seconds",
            'current_weights': self.factor_weights.copy(),
            'traffic_adaptation': {
                'current_period': self.current_traffic_period.value,
                'traffic_intensity': self.traffic_intensity,
                'direction_bias': self.direction_bias.copy()
            },
            'algorithm_characteristics': {
                'learning_enabled': self.enable_learning,
                'explainable': True,
                'adaptive': True,
                'multi_factor': True
            }
        }
    
    def save_model(self, filepath: str):
        """Save the learned model"""
        model_data = {
            'factor_weights': self.factor_weights,
            'performance_history': dict(self.performance_history),
            'total_decisions': self.total_decisions,
            'successful_predictions': self.successful_predictions,
            'adaptation_rate': self.adaptation_rate
        }
        
        with open(filepath, 'w') as f:
            json.dump(model_data, f, indent=2)
    
    def load_model(self, filepath: str):
        """Load a saved model"""
        try:
            with open(filepath, 'r') as f:
                model_data = json.load(f)
            
            self.factor_weights = model_data.get('factor_weights', self.factor_weights)
            self.performance_history = defaultdict(list, model_data.get('performance_history', {}))
            self.total_decisions = model_data.get('total_decisions', 0)
            self.successful_predictions = model_data.get('successful_predictions', 0)
            self.adaptation_rate = model_data.get('adaptation_rate', 0.01)
            
            return True
        except Exception as e:
            print(f"Error loading model: {e}")
            return False

def demonstrate_algorithm():
    """Demonstrate the optimal algorithm with explanations"""
    print("=== Optimal Elevator Dispatcher Demonstration ===")
    
    # Create test scenario
    elevators = [Elevator(i) for i in range(4)]
    elevators[0].current_floor = 0
    elevators[1].current_floor = 5
    elevators[2].current_floor = 12
    elevators[3].current_floor = 18
    
    # Set some elevators in motion
    elevators[1].direction = 'up'
    elevators[1].state = ElevatorState.MOVING_UP
    elevators[2].direction = 'down'
    elevators[2].state = ElevatorState.MOVING_DOWN
    
    # Add some passengers
    elevators[1].passengers = [None, None]  # 2 passengers
    elevators[2].passengers = [None]        # 1 passenger
    
    # Create dispatcher
    dispatcher = OptimalElevatorDispatcher(elevators, enable_learning=True)
    
    # Test different scenarios
    test_calls = [
        ElevatorCall(1, 0, 15, 0.0, CallType.HALL_CALL, 1),      # Ground floor going up
        ElevatorCall(2, 10, 5, 60.0, CallType.HALL_CALL, 2),     # Mid-floor going down
        ElevatorCall(3, 20, 8, 120.0, CallType.HALL_CALL, 1),    # Top floor going down
        ElevatorCall(4, 7, 14, 180.0, CallType.HALL_CALL, 3),    # Mid-floor going up
    ]
    
    for call in test_calls:
        print(f"\n{'='*60}")
        print(f"CALL: Floor {call.origin_floor} → {call.destination_floor} ({call.passenger_count} passengers)")
        print(f"{'='*60}")
        
        # Get detailed explanation
        explanation = dispatcher.explain_decision(call, call.call_time)
        
        print(f"\nTraffic Context:")
        print(f"  Period: {explanation['context']['traffic_period']}")
        print(f"  Intensity: {explanation['context']['traffic_intensity']}")
        print(f"  Direction Bias: {explanation['context']['direction_bias']}")
        
        print(f"\nElevator Evaluations:")
        for elev_id, eval_data in explanation['elevator_evaluations'].items():
            state = eval_data['current_state']
            print(f"  Elevator {elev_id}: Floor {state['floor']}, {state['state']}, "
                  f"Load {state['load']}, Score: {eval_data['total_score']:.3f}")
        
        print(f"\nDecision Reasoning:")
        reasoning_lines = explanation['recommendation']['reasoning'].split('\n')
        for line in reasoning_lines:
            if line.strip():
                print(f"  {line}")
        
        # Actually assign the call
        assigned = dispatcher.assign_call(call, call.call_time)
        print(f"\n→ ASSIGNED TO ELEVATOR {assigned}")
        
        # Simulate performance feedback
        simulated_wait = np.random.normal(45, 15)  # Random wait time
        dispatcher.update_performance(call, max(10, simulated_wait))
    
    # Show final performance summary
    print(f"\n{'='*60}")
    print("PERFORMANCE SUMMARY")
    print(f"{'='*60}")
    
    summary = dispatcher.get_performance_summary()
    for key, value in summary.items():
        if isinstance(value, dict):
            print(f"{key.replace('_', ' ').title()}:")
            for sub_key, sub_value in value.items():
                print(f"  {sub_key.replace('_', ' ').title()}: {sub_value}")
        else:
            print(f"{key.replace('_', ' ').title()}: {value}")

if __name__ == "__main__":
    demonstrate_algorithm()