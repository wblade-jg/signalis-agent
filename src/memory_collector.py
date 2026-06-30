from collector import register_collector 

@register_collector
class MemoryCollector:
    def __init__(self, collect_storage):
        self.stats = {}
        self.collect_storage = collect_storage

    def collect(self):
        self.load_mem_stats()
        self.collect_storage.append(self.get_memory_usage_ratio())

    def get_memory_usage_ratio(self):
        total = self.stats["MemTotal"]
        free = self.stats["MemFree"]
        buffers = self.stats["Buffers"]
        cached = self.stats["Cached"]
    
        available = free + buffers + cached
        used = total - available
        usage_ratio = round(used/total, 2)
        
        metric = {"name": "memory_usage_ratio",
                  "value": usage_ratio,
                  "labels": {}}
        return metric
    
    def load_mem_stats(self):
        with open("/proc/meminfo", "r") as file:
            for line in file:
                parts = line.split()
                if len(parts) >= 2:
                    key = parts[0].replace(":", "")
                    self.stats[key] = int(parts[1])
