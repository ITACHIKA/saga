import logging
import os
import pathlib
from typing import Set

from saga.schedulers import (
    BILScheduler,
    CpopScheduler,
    DuplexScheduler,
    ETFScheduler,
    FastestNodeScheduler,
    FCPScheduler,
    FLBScheduler,
    GDLScheduler,
    HeftScheduler,
    MaxMinScheduler,
    MCTScheduler,
    METScheduler,
    MinMinScheduler,
    OLBScheduler,
    WBAScheduler,
)

from sagaWrapperPython import CppHeftScheduler

logging.basicConfig(level=logging.ERROR)

thisdir = pathlib.Path(__file__).parent.resolve()

# Seven slots: avg-comp, inverse-comm-speed, avg-comm, upward-rank,
# parent-max, placement strategy, argmin. Slot 5 controls BOTH EFT and commit.
# Placement values: array_cpu, array_cpu_optimized, avl_cpu.
# Legacy cpu/cpu_optimized are still accepted by the Python wrapper in slot 5.
cpp_heft_all_cpu_backends = [
    "cpu", "cpu", "cpu", "cpu", "cpu", "array_cpu", "cpu",
]
cpp_heft_array_optimized_backends = [
    "cpu",
    "cpu",
    "cpu",
    "cpu",
    "cpu",
    "array_cpu_optimized",
    "cpu",
]
cpp_heft_avl_backends = [
    "cpu", "cpu", "cpu", "cpu", "cpu", "avl_cpu", "cpu",
]
cpp_heft_most_simd_backends = [
    "simd",
    "simd",
    "simd",
    "cpu",
    "simd",
    "array_cpu",
    "simd",
]

saga_schedulers = {
    # Schedulers included in benchmarking results for the paper
    # "Comparing Task Graph Scheduling Algorithms: An Adversarial Approach"
    # https://arxiv.org/abs/2403.07120
    # "BIL": BILScheduler(),
    # "CPoP": CpopScheduler(),
    # "Duplex": DuplexScheduler(),
    # "ETF": ETFScheduler(),
    # "FCP": FCPScheduler(),
    # "FLB": FLBScheduler(),
    # "FastestNode": FastestNodeScheduler(),
    # "GDL": GDLScheduler(),
    "HEFT": HeftScheduler(),
    # "MCT": MCTScheduler(),
    # "MET": METScheduler(),
    # "MaxMin": MaxMinScheduler(),
    # "MinMin": MinMinScheduler(),
    # "OLB": OLBScheduler(),
    # "WBA": WBAScheduler(),
    # extra scheduler for CppHEFT using different configurations
    # "CppHEFTallCPU_PhaseOnly_FullStats": CppHeftScheduler(
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="full_stats",
    # ),
    # "CppHEFTallCPU_PhaseOnly_FullStatsRDPMC": CppHeftScheduler(
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFTallCPU_PhaseOnly_TimeOnly": CppHeftScheduler(
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="time_only",
    # ),
    # "CppHEFTallCPU_Kernel_FullStats": CppHeftScheduler(
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats",
    # ),
    # "CppHEFTallCPU_Kernel_FullStatsRDPMC": CppHeftScheduler(
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFTallCPU_Kernel_TimeOnly": CppHeftScheduler(
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="time_only",
    # ),
    # "CppHEFTmostSIMD_PhaseOnly_FullStats": CppHeftScheduler(
    #     backend_configuration=cpp_heft_most_simd_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="full_stats",
    # ),
    # "CppHEFTmostSIMD_PhaseOnly_FullStatsRDPMC": CppHeftScheduler(
    #     backend_configuration=cpp_heft_most_simd_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFTmostSIMD_PhaseOnly_TimeOnly": CppHeftScheduler(
    #     backend_configuration=cpp_heft_most_simd_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="time_only",
    # ),
    # "CppHEFTmostSIMD_Kernel_FullStats": CppHeftScheduler(
    #     backend_configuration=cpp_heft_most_simd_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats",
    # ),
    # "CppHEFTmostSIMD_Kernel_FullStatsRDPMC": CppHeftScheduler(
    #     backend_configuration=cpp_heft_most_simd_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFTmostSIMD_Kernel_TimeOnly": CppHeftScheduler(
    #     backend_configuration=cpp_heft_most_simd_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="time_only",
    # ),

    # Keep distinct registration names for each placement strategy: run.py's
    # resume check and performance output paths are keyed by scheduler name.
    # Use matching region/mode settings when comparing the three strategies.
    # "CppHEFTallCPU_Kernel_FullStatsRDPMC": CppHeftScheduler(
    #     scheduler_name="CppHEFTallCPU_Kernel_FullStatsRDPMC",
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFToptimize_eft_FullStatsRDPMC": CppHeftScheduler(
    #     scheduler_name="CppHEFToptimize_eft_FullStatsRDPMC",
    #     backend_configuration=cpp_heft_array_optimized_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFT_AVL_Kernel_FullStatsRDPMC": CppHeftScheduler(
    #     scheduler_name="CppHEFT_AVL_Kernel_FullStatsRDPMC",
    #     backend_configuration=cpp_heft_avl_backends,
    #     measurement_region="kernel_profile",
    #     measurement_mode="full_stats_rdpmc",
    # ),
    # "CppHEFT_Verilator_Phase2Cycles": CppHeftScheduler(
    #     scheduler_name="CppHEFT_Verilator_Phase2Cycles",
    #     backend_configuration=cpp_heft_all_cpu_backends,
    #     measurement_region="phase_profile",
    #     measurement_mode="time_only",
    #     phase2_backend="verilator",
    # ),
}

# Registered below. Pass rtl_example_schedulers() to evaluate_dataset to run
# just these configurations. Repeats reuse matching builds.
# Use a unique name per experiment because resume checks use scheduler names.
def rtl_example_schedulers():
    # V1 uses the default memory. V2 spells out the same zero-latency model.
    configs = {
        "CppHEFT_V1_A4_B4_Tail": dict(
            version="v1", a_lanes=4, b_lanes=4, b_tail=True, d_tail=True,
        ),
        "CppHEFT_V2_A4_B4_C4_D4_Tail": dict(
            version="v2", a_lanes=4, b_lanes=4, c_width=4, d_width=4,
            b_tail=True, d_tail=True,
            memory=dict(model="ideal", read_latency=0, write_latency=0, scan_block=32),
        ),
        # "CppHEFT_V2_A2_B4_C2_D1_NoTail": dict(
        #     version="v2", a_lanes=2, b_lanes=4, c_width=2, d_width=1,
        #     b_tail=False, d_tail=False,
        # ),
    }
    return {
        name: CppHeftScheduler(
            scheduler_name=name,
            backend_configuration=cpp_heft_all_cpu_backends,
            measurement_region="phase_profile",
            measurement_mode="time_only",
            phase2_backend="verilator",
            rtl_config=config,
        )
        for name, config in configs.items()
    }


saga_schedulers.update(rtl_example_schedulers())

exclude_datasets: Set[str] = {
    "bwa",
    "cycles",
    "epigenomics",
    "genome",
    "montage",
    "seismology",
    "soykb",
    "srasearch",
    "blast",
    # exclude the following for testing purpose since cppHeft and Heft produce identical result
    # "in_trees",
    # "out_trees",
    # "chains",
    "predict",
    "stats",
    "train",
    "etl",
}

datadir = thisdir.joinpath("data", "benchmarking")
resultsdir = thisdir.joinpath("results", "benchmarking")
outputdir = thisdir.joinpath("output", "benchmarking")

num_processors = max(1, (os.cpu_count() or 1) - 3)

os.environ["SAGA_DATA_DIR"] = str(thisdir.joinpath("data", "benchmarking"))
