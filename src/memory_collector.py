"""Memory metrics collector.

This module collects memory usage statistics by reading /proc/meminfo and
calculating memory usage ratios.
"""

from collector import register_collector


@register_collector
class MemoryCollector:
    """Collects system memory usage metrics.
    
    Reads /proc/meminfo to obtain memory statistics and calculates the ratio
    of used memory vs total available memory, accounting for buffers and cache.
    
    Metrics produced:
        - memory_usage_ratio: Memory usage ratio (0.0 to 1.0)
    """
    
    def __init__(self):
        """Initialize the collector with an empty stats dictionary."""
        self.stats = {}

    def collect(self):
        """Collect current memory metrics.
        
        Returns:
            list: List of metric dictionaries containing memory usage data.
        """
        metrics = []
        self.load_mem_stats()
        metrics.append(self.get_memory_usage_ratio())
        return metrics

    def get_memory_usage_ratio(self):
        """Calculate memory usage ratio from loaded statistics.
        
        Computes the percentage of memory in use, treating buffers and cache
        as available memory (standard Linux memory accounting).
        
        Returns:
            dict: Metric dictionary with name, value, and labels.
        """
        total = self.stats["MemTotal"]
        free = self.stats["MemFree"]
        buffers = self.stats["Buffers"]
        cached = self.stats["Cached"]

        available = free + buffers + cached
        used = total - available
        usage_ratio = round(used / total, 2)

        metric = {"name": "memory_usage_ratio", "value": usage_ratio, "labels": {}}
        return metric

    def load_mem_stats(self):
        """Load memory statistics from /proc/meminfo.
        
        Parses /proc/meminfo to extract memory-related values (in KB) and
        stores them in the stats dictionary.
        """
        with open("/proc/meminfo", "r") as file:
            for line in file:
                parts = line.split()
                if len(parts) >= 2:
                    key = parts[0].replace(":", "")
                    self.stats[key] = int(parts[1])
