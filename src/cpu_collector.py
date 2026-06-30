import time
from collector import register_collector 

@register_collector
class CPUCollector:
    def __init__(self, collect_storage):
        self.stats_cached = self.load_cpu_stats()
        self.collect_storage = collect_storage

    def collect(self):
        new_stats = self.load_cpu_stats() 
        self.collect_storage.append(self.get_total_cpu_usage_ratio(new_stats))

    def get_total_cpu_usage_ratio(self, cpu_stats):
        prev_total = self.stats_cached["global"]["total"]
        prev_idle = self.stats_cached["global"]["ticks"][3]

        curr_total = cpu_stats["global"]["total"]
        curr_idle = cpu_stats["global"]["ticks"][3]

        delta_total = curr_total - prev_total
        delta_idle = curr_idle - prev_idle

        usage_ratio = round(1 - (delta_idle / delta_total), 2) if delta_total > 0 else 0.0
        metric = {"name": "cpu_total_usage",
                  "value": usage_ratio,
                  "labels": {}} # I can add labels from outside using update: get_total_cpu_usage_ratio()[labels].update() 
        return metric

    def load_cpu_stats(self):
        stats = {"global":{}, "cores":{}}
        with open("/proc/stat", "r") as file:
            for index, line in enumerate(file):
                metrics = line.split()
                ticks = [int(x) for x in metrics[1:]]
                if index == 0:
                    stats["global"] = {
                            "ticks": ticks,
                            "total": sum(ticks)}
                elif index <= 4:
                    stats["cores"].update({
                        metrics[0]: {
                            "ticks": ticks,
                            "total_ticks": sum(ticks)}})
        return stats
