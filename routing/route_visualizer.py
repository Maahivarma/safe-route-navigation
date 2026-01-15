"""
Route Visualization Component
Displays route on map-like interface with safety indicators
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from typing import List, Dict
import numpy as np


class RouteVisualizer:
    """Visualize routes with safety indicators"""
    
    def __init__(self):
        self.colors = {
            'very_safe': '#00FF00',      # Green
            'safe': '#90EE90',           # Light green
            'moderate': '#FFD700',       # Yellow/Gold
            'caution': '#FFA500',       # Orange
            'unsafe': '#FF4500',         # Red-orange
            'very_unsafe': '#FF0000'     # Red
        }
    
    def get_safety_color(self, safety_score: float) -> str:
        """Get color based on safety score"""
        if safety_score >= 0.8:
            return self.colors['very_safe']
        elif safety_score >= 0.6:
            return self.colors['safe']
        elif safety_score >= 0.4:
            return self.colors['moderate']
        elif safety_score >= 0.3:
            return self.colors['caution']
        elif safety_score >= 0.2:
            return self.colors['unsafe']
        else:
            return self.colors['very_unsafe']
    
    def visualize_route(
        self,
        route: List[str],
        route_analysis: List[Dict],
        warnings: List[Dict] = None,
        save_path: str = None
    ):
        """
        Visualize route with safety indicators
        
        Args:
            route: List of road IDs in the route
            route_analysis: List of dictionaries with safety analysis for each road
            warnings: List of warning dictionaries
            save_path: Optional path to save the visualization
        """
        fig, ax = plt.subplots(figsize=(14, 10))
        
        # Create positions for roads (simplified grid layout)
        positions = {}
        n = len(route)
        
        # Arrange roads in a path-like layout
        for i, road_id in enumerate(route):
            angle = 2 * np.pi * i / n
            x = np.cos(angle) * (1 + i * 0.1)
            y = np.sin(angle) * (1 + i * 0.1)
            positions[road_id] = (x, y)
        
        # Draw route segments
        for i in range(len(route) - 1):
            start_road = route[i]
            end_road = route[i + 1]
            
            # Get safety score for this segment
            safety_info = next(
                (r for r in route_analysis if r['road_id'] == start_road),
                {'safety_score': 0.5}
            )
            safety_score = safety_info['safety_score']
            
            # Draw line with color based on safety
            color = self.get_safety_color(safety_score)
            x_coords = [positions[start_road][0], positions[end_road][0]]
            y_coords = [positions[start_road][1], positions[end_road][1]]
            
            ax.plot(x_coords, y_coords, color=color, linewidth=4, alpha=0.7, zorder=1)
            
            # Add arrow
            dx = x_coords[1] - x_coords[0]
            dy = y_coords[1] - y_coords[0]
            ax.arrow(
                x_coords[0] + 0.7 * dx, y_coords[0] + 0.7 * dy,
                0.2 * dx, 0.2 * dy,
                head_width=0.1, head_length=0.1,
                fc=color, ec=color, zorder=2
            )
        
        # Draw road nodes
        for road_id in route:
            safety_info = next(
                (r for r in route_analysis if r['road_id'] == road_id),
                {'safety_score': 0.5}
            )
            safety_score = safety_info['safety_score']
            color = self.get_safety_color(safety_score)
            
            x, y = positions[road_id]
            
            # Draw circle for road node
            circle = plt.Circle((x, y), 0.15, color=color, zorder=3, edgecolor='black', linewidth=2)
            ax.add_patch(circle)
            
            # Add road ID label
            ax.text(x, y, road_id.replace('BLR_', ''), 
                   ha='center', va='center', fontsize=8, fontweight='bold', zorder=4)
            
            # Add safety score
            ax.text(x, y - 0.3, f'{safety_score:.2f}', 
                   ha='center', va='center', fontsize=7, zorder=4)
        
        # Mark start and end
        start_pos = positions[route[0]]
        end_pos = positions[route[-1]]
        
        ax.plot(start_pos[0], start_pos[1], 'o', color='blue', markersize=15, 
               label='Start', zorder=5, markeredgecolor='white', markeredgewidth=2)
        ax.plot(end_pos[0], end_pos[1], 's', color='purple', markersize=15, 
               label='Destination', zorder=5, markeredgecolor='white', markeredgewidth=2)
        
        # Add warning markers
        if warnings:
            for warning in warnings:
                if 'road' in warning:
                    road_id = warning['road']
                    if road_id in positions:
                        x, y = positions[road_id]
                        ax.plot(x, y, 'X', color='red', markersize=20, 
                               markeredgecolor='yellow', markeredgewidth=3, zorder=6)
        
        # Create legend
        legend_elements = [
            mpatches.Patch(color=self.colors['very_safe'], label='Very Safe (≥0.8)'),
            mpatches.Patch(color=self.colors['safe'], label='Safe (0.6-0.8)'),
            mpatches.Patch(color=self.colors['moderate'], label='Moderate (0.4-0.6)'),
            mpatches.Patch(color=self.colors['caution'], label='Caution (0.3-0.4)'),
            mpatches.Patch(color=self.colors['unsafe'], label='Unsafe (0.2-0.3)'),
            mpatches.Patch(color=self.colors['very_unsafe'], label='Very Unsafe (<0.2)'),
            plt.Line2D([0], [0], marker='o', color='w', markerfacecolor='blue', 
                      markersize=10, label='Start Point'),
            plt.Line2D([0], [0], marker='s', color='w', markerfacecolor='purple', 
                      markersize=10, label='Destination'),
        ]
        
        if warnings:
            legend_elements.append(
                plt.Line2D([0], [0], marker='X', color='w', markerfacecolor='red', 
                          markersize=15, markeredgecolor='yellow', markeredgewidth=2, label='Warning')
            )
        
        ax.legend(handles=legend_elements, loc='upper left', fontsize=9)
        
        ax.set_title('Women\'s Safety Route Visualization\n(Color indicates safety level)', 
                    fontsize=14, fontweight='bold', pad=20)
        ax.set_xlabel('Route Map', fontsize=11)
        ax.set_ylabel('Safety Level', fontsize=11)
        ax.grid(True, alpha=0.3)
        ax.set_aspect('equal')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Route visualization saved to: {save_path}")
        
        plt.show()


def visualize_safety_heatmap(route_analysis: List[Dict], save_path: str = None):
    """
    Create a heatmap showing safety scores along the route
    
    Args:
        route_analysis: List of dictionaries with safety analysis
        save_path: Optional path to save the visualization
    """
    fig, ax = plt.subplots(figsize=(12, 6))
    
    roads = [r['road_id'] for r in route_analysis]
    scores = [r['safety_score'] for r in route_analysis]
    
    # Create color map
    colors = []
    for score in scores:
        if score >= 0.8:
            colors.append('#00FF00')
        elif score >= 0.6:
            colors.append('#90EE90')
        elif score >= 0.4:
            colors.append('#FFD700')
        elif score >= 0.3:
            colors.append('#FFA500')
        elif score >= 0.2:
            colors.append('#FF4500')
        else:
            colors.append('#FF0000')
    
    # Create bar chart
    bars = ax.bar(range(len(roads)), scores, color=colors, edgecolor='black', linewidth=1.5)
    
    # Add value labels on bars
    for i, (bar, score) in enumerate(zip(bars, scores)):
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
               f'{score:.2f}',
               ha='center', va='bottom', fontweight='bold')
    
    ax.set_xlabel('Road Segment', fontsize=12, fontweight='bold')
    ax.set_ylabel('Safety Score', fontsize=12, fontweight='bold')
    ax.set_title('Safety Score Along Route', fontsize=14, fontweight='bold', pad=15)
    ax.set_xticks(range(len(roads)))
    ax.set_xticklabels([r.replace('BLR_', '') for r in roads], rotation=45, ha='right')
    ax.set_ylim(0, 1.1)
    ax.grid(True, alpha=0.3, axis='y')
    
    # Add horizontal lines for safety thresholds
    ax.axhline(y=0.8, color='green', linestyle='--', alpha=0.5, label='Very Safe')
    ax.axhline(y=0.6, color='lightgreen', linestyle='--', alpha=0.5, label='Safe')
    ax.axhline(y=0.4, color='yellow', linestyle='--', alpha=0.5, label='Moderate')
    ax.axhline(y=0.2, color='red', linestyle='--', alpha=0.5, label='Unsafe')
    
    ax.legend(loc='upper right')
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"Safety heatmap saved to: {save_path}")
    
    plt.show()
