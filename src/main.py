import time
import grpc
import logging
from generated import metrics_pb2, metrics_pb2_grpc

GRPC_SERVER_ADDRESS = 'localhost:50051'
CPU_STATS_PATH = "/proc/stat"
MEM_INFO_PATH = "/proc/meminfo"
COLLECTION_INTERVAL_SECS = 3

logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s [%(levelname)s] - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

def collect_and_send_metrics(grpc_channel, interval):
    stub = metrics_pb2_grpc.ExporterServiceStub(grpc_channel)
    
    prev_total, prev_idle = get_cpu_ticks()

    while True:
        time.sleep(interval)
        
        curr_total, curr_idle = get_cpu_ticks()
        
        delta_total = curr_total - prev_total
        delta_idle = curr_idle - prev_idle
        
        cpu_fraction = round(1 - (delta_idle / delta_total), 2) 
        mem_fraction = get_memory_usage_fraction()
        
        logging.info(f"Métricas Locales - CPU: {cpu_fraction} | MEM: {mem_fraction}")

        snapshot = metrics_pb2.Snapshot()
        
        add_metric(snapshot, 
                   "system_cpu_usage_fraction", 
                   cpu_fraction, 
                   {"env": "production", "host": "server-01"})
        
        add_metric(snapshot,
                   "system_memory_usage_fraction",
                   mem_fraction,
                   {"env": "production", "host": "server-01"})
        
        snapshot.timestamp.GetCurrentTime()

        try:
            stub.send_snapshot(snapshot, timeout=2) 
            logging.info("Metricas enviadas exitosamente.")
        except grpc.RpcError as e:
            logging.error(f"Fallo en envio gRPC ({e.code()}): {e.details()}")

        prev_total, prev_idle = curr_total, curr_idle

def add_metric(snapshot, name, value, labels):
    metric = snapshot.metrics.add()
    metric.name = name
    metric.value = value
    metric.labels.update(labels)

def get_cpu_ticks():
    with open(CPU_STATS_PATH, "r") as file:
        line_parts = file.readline().split()
        cpu_ticks = [int(tick) for tick in line_parts[1:]] 
        total_ticks = sum(cpu_ticks)
        idle_ticks = cpu_ticks[3]
        return total_ticks, idle_ticks

def get_memory_usage_fraction():
    mem_metrics = {}
    with open(MEM_INFO_PATH, "r") as file:
        for line in file:
            parts = line.split()
            if len(parts) >= 2:
                key = parts[0].replace(":", "")
                mem_metrics[key] = int(parts[1])
                
    total = mem_metrics.get("MemTotal", 1)
    free = mem_metrics.get("MemFree", 0)
    buffers = mem_metrics.get("Buffers", 0)
    cached = mem_metrics.get("Cached", 0)
    
    available = free + buffers + cached
    used = total - available
    
    return round(used / total, 2)

def main():
    logging.info(f"Iniciando agente de telemetría en {GRPC_SERVER_ADDRESS}...")
    with grpc.insecure_channel(GRPC_SERVER_ADDRESS) as channel:
        try:
            collect_and_send_metrics(channel, COLLECTION_INTERVAL_SECS)
        except KeyboardInterrupt:
            logging.info("Agente detenido por el usuario.")

if __name__ == '__main__':
    main()
