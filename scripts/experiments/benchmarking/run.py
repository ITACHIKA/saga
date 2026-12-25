import logging
import pathlib
import random
from multiprocessing import Pool
from typing import Dict, List, Optional, Tuple

import filelock
import pandas as pd
from common import (
    datadir,
    exclude_datasets,
    num_processors,
    resultsdir,
    saga_schedulers,
)
from tqdm import tqdm

from sagaWrapperPython import CppHeftScheduler

from saga import Scheduler
from saga.schedulers.data import Dataset

# Global variables for worker processes
_worker_resultsdir: pathlib.Path
_worker_schedulers: Dict[str, Scheduler]

RTL_METRIC_COLUMNS = {
    "cycles": "RTL Cycles",
    "parent_stalls": "RTL Parent Stalls",
    "commit_stalls": "RTL Commit Stalls",
    "forward_hits": "RTL Forward Hits",
    "overlap_cycles": "RTL Overlap Cycles",
    "scan_records": "RTL Scan Records",
    "shift_records": "RTL Shift Records",
    "b_active_cycles": "RTL B Active Cycles",
    "b_wait_cycles": "RTL B Wait Cycles",
    "skipped_records": "RTL Skipped Records",
    "rtl_version": "RTL Version",
    "build_seconds": "RTL Build Seconds",
    "cache_hit": "RTL Cache Hit",
    "memory_model": "RTL Memory Model",
    "memory_read_latency": "RTL Memory Read Latency",
    "memory_write_latency": "RTL Memory Write Latency",
    "memory_scan_block": "RTL Memory Scan Block",
    "task_count": "RTL Tasks",
    "processor_count": "RTL Processors",
    "edge_count": "RTL Edges",
    "max_tasks": "RTL Max Tasks",
    "max_procs": "RTL Max Procs",
    "max_edges": "RTL Max Edges",
    "a_lanes": "RTL A Lanes",
    "b_lanes": "RTL B Lanes",
    "c_width": "RTL C Width",
    "d_width": "RTL D Width",
    "b_tail": "RTL B Tail",
    "d_tail": "RTL D Tail",
    "enable_overlap": "RTL Enable Overlap",
    "enable_forward": "RTL Enable Forward",
    "backpressure": "RTL Backpressure",
    "a_mul_latency": "RTL A MUL Latency",
    "a_add_latency": "RTL A ADD Latency",
    "b_add_latency": "RTL B ADD Latency",
    "a_mul_ii": "RTL A MUL II",
    "a_add_ii": "RTL A ADD II",
    "b_add_ii": "RTL B ADD II",
    "startup_cycles": "RTL Startup Cycles",
    "other_cycles": "RTL Other Cycles",
    "a_active_cycles": "RTL A Active Cycles",
    "c_active_cycles": "RTL C Active Cycles",
    "d_active_cycles": "RTL D Active Cycles",
    "ab_overlap_cycles": "RTL AB Overlap Cycles",
    "ac_overlap_cycles": "RTL AC Overlap Cycles",
    "ad_overlap_cycles": "RTL AD Overlap Cycles",
    "b_tail_hits": "RTL B Tail Hits",
    "d_tail_hits": "RTL D Tail Hits",
    "d_shift_groups": "RTL D Shift Groups",
    "d_shift_overlap": "RTL D Shift Overlap Cycles",
    "ab_same_cycles": "RTL AB Same Task Cycles",
    "ab_cross_cycles": "RTL AB Cross Task Cycles",
    "bc_overlap_cycles": "RTL BC Overlap Cycles",
    "abc_overlap_cycles": "RTL ABC Overlap Cycles",
    "a_buffer_wait": "RTL A Buffer Wait",
    "b_a_wait": "RTL B Wait A",
    "b_commit_wait": "RTL B Wait Commit",
    "c_b_wait": "RTL C Wait B",
    "lane_cycles": "RTL B Lane Cycles",
    "lane_candidates": "RTL B Lane Candidates",
    "lane_utilization": "RTL B Lane Utilization",
    **{f"mask_{i}": f"RTL Active Mask {i:04b}" for i in range(16)},
}
RESULT_COLUMNS = [
    "Dataset",
    "Instance",
    "Scheduler",
    "Repeat",
    "Makespan",
    "Phase2 Backend",
    *RTL_METRIC_COLUMNS.values(),
]


def _init_worker(results_dir: pathlib.Path, schedulers: Dict[str, Scheduler]):
    """Initialize worker process with shared state."""
    global _worker_resultsdir, _worker_schedulers
    _worker_resultsdir = results_dir
    _worker_schedulers = schedulers


def _evaluate_instance(args: Tuple[str, str]) -> List[Dict]:
    """Evaluate a single instance with all schedulers.

    Args:
        args: Tuple of (dataset_name, instance_name)

    Returns:
        List of result dictionaries.
    """
    dataset_name, instance_name = args
    dataset = Dataset(name=dataset_name)
    instance = dataset.get_instance(instance_name)
    savepath = _worker_resultsdir.joinpath(f"{dataset_name}.csv")
    lock_path = savepath.with_suffix(".csv.lock")

    cpp_heft_repeats = 3

    results = []
    for scheduler_name, scheduler in _worker_schedulers.items():
        # Capture backend counters immediately after each repeated schedule call:
        # CppHeftScheduler.last_backend_metrics describes only the latest call.
        schedule_runs = []
        current_results = []
        # Check if already finished (with lock to avoid race condition)
        with filelock.FileLock(lock_path):
            if savepath.exists():
                finished_df = pd.read_csv(savepath)
                finished = set(
                    zip(
                        finished_df["Dataset"],
                        finished_df["Instance"],
                        finished_df["Scheduler"],
                    )
                )
                if (dataset_name, instance_name, scheduler_name) in finished:
                    logging.info(
                        "  %s/%s/%s already finished. Skipping.",
                        dataset_name,
                        instance_name,
                        scheduler_name,
                    )
                    continue
        # Placement is carried by the adapter's seven-slot configuration.
        # Pass run metadata for every C++ adapter, regardless of its display name.
        if isinstance(scheduler, CppHeftScheduler):
            extra_params = {}
            extra_params["dataset_name"] = dataset_name
            extra_params["instance_name"] = instance_name
            extra_params["scheduler_name"] = scheduler_name
            for i in range(1, cpp_heft_repeats + 1):
                extra_params["repeats_id"] = i
                schedule = scheduler.schedule(
                    network=instance.network,
                    task_graph=instance.task_graph,
                    extra_param=extra_params,
                )
                schedule_runs.append((schedule, scheduler.last_backend_metrics))
        else:
            schedule = scheduler.schedule(
                network=instance.network, task_graph=instance.task_graph
            )
            schedule_runs.append((schedule, {}))
        # print(scheduler_name)
        # pdb.set_trace()
        # schedule = CppHeftScheduler().schedule(
        #     network=instance.network, task_graph=instance.task_graph)
        for repeat_id, (schedule, backend_metrics) in enumerate(schedule_runs, start=1):
            makespan = schedule.makespan
            result = {
                "Dataset": dataset_name,
                "Instance": instance_name,
                "Scheduler": scheduler_name,
                "Repeat": repeat_id,
                "Makespan": makespan,
                "Phase2 Backend": backend_metrics.get(
                    "backend", getattr(scheduler, "phase2_backend", None)
                ),
            }
            for metric_name, column_name in RTL_METRIC_COLUMNS.items():
                result[column_name] = backend_metrics.get(metric_name)
            results.append(result)
            current_results.append(result)

        # Write result immediately with lock
        with filelock.FileLock(lock_path):
            result_df = pd.DataFrame(current_results, columns=RESULT_COLUMNS)
            if savepath.exists():
                # Migrate an older five-column benchmark file before appending.
                # Without this, header-less CSV append would shift new values
                # into the wrong columns.
                existing_df = pd.read_csv(savepath)
                existing_columns = list(existing_df.columns)
                output_columns = existing_columns + [
                    column
                    for column in RESULT_COLUMNS
                    if column not in existing_columns
                ]
                if output_columns != existing_columns:
                    existing_df.reindex(columns=output_columns).to_csv(
                        savepath, index=False
                    )
                result_df.reindex(columns=output_columns).to_csv(
                    savepath, mode="a", header=False, index=False
                )
            else:
                result_df.to_csv(savepath, index=False)

        logging.info(
            "  %s/%s/%s: %.4f", dataset_name, instance_name, scheduler_name, makespan
        )

    return results


def evaluate_dataset(
    resultsdir: pathlib.Path,
    dataset_name: str,
    schedulers: Optional[Dict[str, Scheduler]] = None,
    overwrite: bool = False,
    num_workers: int = num_processors,
    shuffle: bool = True,
    seed: int = 42,
):
    """Evaluate a dataset using multiprocessing.

    Args:
        resultsdir: The directory to save the results.
        dataset_name: The name of the dataset.
        schedulers: The schedulers to evaluate. Defaults to None (all schedulers).
        overwrite: Whether to overwrite existing results. Defaults to False.
        num_workers: Number of worker processes.
        shuffle: Whether to shuffle instances to distribute work evenly.
        seed: Random seed for shuffling.
    """
    savepath = resultsdir.joinpath(f"{dataset_name}.csv")
    savepath.parent.mkdir(exist_ok=True, parents=True)

    if overwrite and savepath.exists():
        savepath.unlink()

    schedulers = schedulers or saga_schedulers
    dataset = Dataset(name=dataset_name)
    instance_names = dataset.instances

    logging.info("Dataset %s has %d instances.", dataset_name, len(instance_names))

    # Create list of (dataset_name, instance_name) tuples
    work_items = [(dataset_name, name) for name in instance_names]

    # Shuffle to distribute expensive instances across workers
    if shuffle:
        random.Random(seed).shuffle(work_items)

    # Run in parallel with progress bar
    # with Pool(
    #     processes= num_workers,
    #     initializer=_init_worker,
    #     initargs=(resultsdir, schedulers),
    # ) as pool:
    #     list(
    #         tqdm(
    #             pool.imap_unordered(_evaluate_instance, work_items),
    #             total=len(work_items),
    #             desc=f"Evaluating {dataset_name}",
    #             unit="instance",
    #         )
    #     )

    # Serial execution for debugging
    _init_worker(resultsdir, schedulers)
    list(
        tqdm(
            map(_evaluate_instance, work_items),
            total=len(work_items),
            desc=f"Evaluating {dataset_name}",
            unit="instance",
        )
    )

# A temporary list of datasets to include in the benchmarking. Mostly for selecting a few DS for testing purpose.
# If empty, dataset include and exclude will follow common.py's list
include_datasets: List[str] = [
    # "in_trees_l6_b2_n8_ccr1",
    # "in_trees_l8_b2_n8_ccr1",
    # "in_trees_l10_b2_n8_ccr1",
]

def main():
    datasets = [path.name for path in datadir.iterdir() if path.is_dir()]
    if include_datasets is not None and len(include_datasets) > 0:
        for dataset in include_datasets:
            logging.info("Evaluating dataset %s", dataset)
            evaluate_dataset(resultsdir, dataset, overwrite=True)
    else:
        for dataset in datasets:
            if dataset in exclude_datasets:
                logging.info("Skipping excluded dataset %s", dataset)
                continue
            logging.info("Evaluating dataset %s", dataset)
            evaluate_dataset(resultsdir, dataset, overwrite=True)


if __name__ == "__main__":
    main()
