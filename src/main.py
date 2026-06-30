from collector import collectors_registered
import cpu_collector
import memory_collector

metrics = []

for class_collector in collectors_registered:
    collector = class_collector(metrics)
    collector.collect()
print(metrics)
