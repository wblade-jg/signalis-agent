"""Collector registry and metric formatting utilities.

This module provides the core infrastructure for registering metric collectors
and formatting metrics in Prometheus exposition format.
"""

from generated import metrics_pb2

collectors_registered = []

global_labels = {}


def register_collector(collector):
    """Register a collector class to be executed on each collection cycle.
    
    This decorator automatically instantiates the collector and adds it
    to the global registry. All registered collectors will have their
    collect() method called during each scrape interval.
    
    Args:
        collector: A collector class with a collect() method that returns
                   a list of metric dictionaries.
    
    Returns:
        The collector class (unmodified).
        
    Example:
        @register_collector
        class CPUCollector:
            def collect(self):
                return [{"name": "cpu_usage", "value": 0.75, "labels": {}}]
    """
    collectors_registered.append(collector())


def wrap_metric(metric):
    """Wrap a raw metric dictionary into a gRPC Metric message.
    
    Converts a Python dictionary representation of a metric into a protobuf
    Metric message, merging in any global labels that have been configured.
    
    Args:
        metric: Dictionary with keys 'name' (str), 'value' (float), and 
                'labels' (dict of str->str).
    
    Returns:
        metrics_pb2.Metric: A protobuf Metric message ready for gRPC transport.
    """
    wrapper = metrics_pb2.Metric()
    wrapper.name = metric["name"]
    wrapper.value = metric["value"]
    wrapper.labels.update(metric["labels"])
    if global_labels:
        wrapper.labels.update(global_labels)
    return wrapper


def add_global_labels(labels):
    """Add labels that will be attached to all metrics.
    
    Global labels are useful for adding environment-wide context like
    environment name, datacenter, or hostname to every metric.
    
    Args:
        labels: Dictionary of label key-value pairs to add globally.
        
    Example:
        add_global_labels({"env": "production", "region": "us-east-1"})
    """
    global_labels.update(labels)


def format_metric(metric):
    """Format a metric in Prometheus exposition format.
    
    Converts a protobuf Metric message into the text-based format used
    by Prometheus for metric exposition.
    
    Args:
        metric: A metrics_pb2.Metric protobuf message.
    
    Returns:
        str: Formatted metric string in Prometheus format.
        
    Example:
        format_metric(metric)
        # Returns: 'cpu_usage{env="production",host="server-01"} 0.75'
    """
    labels = ",".join(f'{k}="{v}"' for k, v in sorted(metric.labels.items()))
    suffix = f"{{{labels}}}" if metric.labels else ""
    return f"{metric.name}{suffix} {metric.value:g}"
