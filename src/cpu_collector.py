"""CPU metrics collector.

This module collects CPU usage statistics by reading /proc/stat and
calculating usage ratios based on time deltas.
"""

from collector import register_collector


@register_collector
class CPUCollector:
    """Collects system-wide CPU usage metrics.
    
    Reads /proc/stat to obtain CPU tick counts and calculates the ratio
    of active time vs idle time. Maintains cached state between collections
    to compute deltas.
    
    Metrics produced:
        - cpu_total_usage: Total CPU usage ratio (0.0 to 1.0)
    """
    
    def __init__(self):
        """Initialize the collector with baseline CPU statistics."""
        self.stats_cached = self.load_cpu_stats()

    def collect(self):
        """Collect current CPU metrics.
        
        Returns:
            list: List of metric dictionaries containing CPU usage data.
        """
        metrics = []
        new_stats = self.load_cpu_stats()
        metrics.append(self.get_total_cpu_usage_ratio(new_stats))
        self.stats_cached = new_stats
        return metrics

    def get_total_cpu_usage_ratio(self, cpu_stats):
        """Calculate total CPU usage ratio from current and cached stats.
        
        Computes the percentage of CPU time spent in non-idle states by
        comparing tick deltas between the current reading and the previously
        cached reading.
        
        Args:
            cpu_stats: Dictionary with current CPU statistics.
        
        Returns:
            dict: Metric dictionary with name, value, and labels.
        """
        prev_total = self.stats_cached["global"]["total"]
        prev_idle = self.stats_cached["global"]["ticks"][3]

        curr_total = cpu_stats["global"]["total"]
        curr_idle = cpu_stats["global"]["ticks"][3]

        delta_total = curr_total - prev_total
        delta_idle = curr_idle - prev_idle

        usage_ratio = (
            round(1 - (delta_idle / delta_total), 2) if delta_total > 0 else 0.0
        )
        metric = {
            "name": "cpu_total_usage",
            "value": usage_ratio,
            "labels": {},
        }
        # I can add labels from outside using update: get_total_cpu_usage_ratio()[labels].update()
        return metric

    def load_cpu_stats(self):
        """Load CPU statistics from /proc/stat.
        
        Reads the first few lines of /proc/stat to extract tick counts for
        the global CPU and individual cores.
        
        Returns:
            dict: Dictionary containing 'global' and 'cores' CPU statistics.
        """
        stats = {"global": {}, "cores": {}}
        with open("/proc/stat", "r") as file:
            for index, line in enumerate(file):
                metrics = line.split()
                ticks = [int(x) for x in metrics[1:]]
                if index == 0:
                    stats["global"] = {"ticks": ticks, "total": sum(ticks)}
                elif index <= 4:
                    stats["cores"].update(
                        {metrics[0]: {"ticks": ticks, "total_ticks": sum(ticks)}}
                    )
        return stats
