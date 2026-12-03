# November 26 dataset — offline Multi-SLAM resolution experiments completed December 2, 2026

**Project:** Cooperative Multi-Robot Mapping: A Dual-SLAM Approach via Wireless Edge Computing  
**Lab:** TWIST Lab, University of Texas at Arlington  
**Research lead:** Dr. Debashri Roy  
**Status:** All six offline reconstructions and nine corrected map-level comparisons completed December 2. Initial visual validation completed; RF integration and controlled split-area exploration remain outstanding.

This report concerns the November 26 recording processed on December 2, not the new December 2 Run 05 recording. See [Run 05](../experiments/dec02_resolution/README.md) for the latter.

## Architecture and responsibility boundaries

Robot A is the leader and Robot B is the follower in the proposed end-to-end RF-assisted mapping architecture. The intended RF path uses USRP B210 radios to transmit Robot B's adapted LiDAR measurements and metadata to Robot A for leader-side integration. The communication experiments are being evaluated separately by collaborators using recorded ROS 2 LiDAR data. Successful end-to-end radio-to-SLAM integration has **not** yet been verified.

The **demonstrated** baseline is a map-level Multi-SLAM prototype: independent ROS 2 Humble SLAM Toolbox mapping for each robot, rigid registration of saved occupancy grids, and conservative map fusion. A live fused-map *preview* previously ran on Robot A with a fixed B-to-A transform; it was not a jointly optimized pose graph or a navigation-certified global map. Robot motion was manually controlled during the recordings.

## November 26 data and LiDAR angular resolution

The November 26 combined bag contains 81,152 messages over approximately 732 seconds. Relevant normalized scan counts are:

| Source | Normalized samples per scan | Approximate angular increment | Scans in the selected recording |
|---|---:|---:|---:|
| Robot A `/robot_a/scan_fixed` | 1,440 | 0.250000° | 8,768 |
| Robot B `/robot_b/scan_fixed` | 1,440 | 0.250174° | 7,411 |

Recorded raw LiDAR angular increments are approximately 0.216° (variable). Robot B's normalized scan metadata spans both 0° and 360°, so its angular increment differs slightly from Robot A's. Robot B's recorded `time_increment` and `scan_time` are both zero and must not be invented during processing.

The controlled angular-downsampling configurations are **1,440 (~0.25°), 720 (~0.5°), and 360 (~1°)** samples per scan. Downsampling takes every second/fourth angular sample respectively, preserves original message timestamps and odometry, and updates scan angular metadata. This is offline LiDAR-resolution evaluation, not proof of RF throughput adaptation.

## Timestamp-corrected replay

The original recording contains arrival-time offsets relative to sensor headers. Median offsets observed:

| Source | Median bag-time minus sensor-header-time |
|---|---:|
| Robot A normalized LiDAR | 0.010 s |
| Robot A odometry | 0.110 s |
| Robot B normalized LiDAR | 0.808 s |
| Robot B odometry | 0.827 s |

Separate offline replay bags are created using measurement-header timestamps, original static transforms, and odometry-derived `/tf` messages. The raw November 26 bag is not modified.

All six local replay datasets were created in `experiments/nov26_resolution/bags/`. Generated replay bags are intentionally excluded from Git; the reconstruction scripts and final results are archived. Local scripts currently used include:

- `experiments/nov26_resolution/scripts/build_robot_a_replay.py`
- `experiments/nov26_resolution/scripts/build_robot_b_replay.py`
- `experiments/nov26_resolution/scripts/downsample_robot_a.py`
- `experiments/nov26_resolution/scripts/downsample_robot_b.py`
- `experiments/nov26_resolution/scripts/run_remaining_maps.py`
- `experiments/nov26_resolution/scripts/analyze_multi_slam_corrected.py`

Use the corrected analysis, not preliminary coverage outputs.

## Verified offline fusion baseline (corrected occupancy classification)

`scripts/dual_slam_fusion_nov26.py` previously contained a map-loading classification bug that treated PGM values `>= 205` as free, incorrectly converting unknown (205) to free. The corrected local script classifies PGM `>= 250` as free, `<= 100` as occupied, and intermediate values as unknown. The correction has been executed locally and reproduced.

Corrected outputs from the November 26 saved-map fusion:

| Metric | Corrected result |
|---|---:|
| Rigid alignment rotation, Robot B → Robot A | −2.50° |
| X translation | 0.000 m |
| Y translation | +0.700 m |
| Obstacle proximity score | 0.8924 |
| Registration conflict ratio | 0.0147 (1.47%) |
| Known-cell overlap | 19,395 cells |
| Registration objective | 2.0114 |

The conflict ratio is an algorithm-specific registration diagnostic with an obstacle-neighborhood tolerance, **not** physical map error or accuracy.

For the provisional common rectangular evaluation area used in the corrected baseline analysis (**34,736 cells at 0.05 m/cell**):

| Metric | Cells | Percent of provisional rectangle |
|---|---:|---:|
| Robot A observed | 20,964 | 60.35% |
| Robot B observed, aligned | 20,355 | 58.60% |
| Joint observed union | 21,924 | 63.12% |
| Observed only by Robot B | 960 | 2.76 percentage points added |
| Unobserved by either robot | 12,812 | 36.88% |
| Fused output known cells after conservative conflict handling | 21,326 | 61.39% |

The rectangle is **not** an independently surveyed laboratory floor plan. These measurements quantify occupancy-grid observability relative to that specific evaluation region, not percentage of true room area. Unknown cells do not automatically imply physical LiDAR occlusion. Union-of-observations coverage and known coverage of the conservative fused output are different metrics.

## November 26 dataset reconstruction — completed December 2

All six timestamp-corrected / angular-downsampled datasets and all six final PGM/YAML maps were generated locally. The 1440-sample Robot A replay used 0.25x playback and the other runs used 0.5x; this difference is a potential confound, and not every scan is necessarily accepted by SLAM Toolbox. Original source recordings remain unchanged.

| Robot | Samples | Native saved map dimensions (width x height) | Observed cells | Observed area (m²) |
|---|---:|---|---:|---:|
| A | 1440 | 231 x 184 | 20996 | 52.4900 |
| A | 720 | 232 x 182 | 19369 | 48.4225 |
| A | 360 | 231 x 181 | 17077 | 42.6925 |
| B | 1440 | 207 x 166 | 20509 | 51.2725 |
| B | 720 | 243 x 201 | 19061 | 47.6525 |
| B | 360 | 212 x 167 | 17012 | 42.5300 |

## Corrected rasterization and registration

The initial nine-combination analysis was superseded: rounding cell-center coordinates with np.rint collapsed alternating rows in A720 (19369 original observed cells became 10155). Floor-based half-open cell indexing with a small numerical tolerance preserved the observed count for all six unwarped rasters. The local implementation uses px = floor(wx/SCALE + CENTER + 1e-9), py = SIZE - 1 - floor(wy/SCALE + CENTER + 1e-9). B720 also required separate registration because reusing the baseline inter-robot transform yielded poor alignment.

The following parameters are empirical search results under the existing pixel-affine convention, not independently surveyed physical poses:

| Source to reference | Angle (degrees) | tx (m) | ty (m) | Neighborhood-tolerant registration conflict |
|---|---:|---:|---:|---:|
| A720 to A1440 | 0.5 | 0 | 0 | 0.105% |
| A360 to A1440 | 0.5 | 0 | 0 | 0.000% |
| B720 to B1440 | 20.5 | 0.30 | -0.30 | 0.706% |
| B360 to B1440 | 2.0 | 0.10 | -0.05 | 0.131% |
| B1440 to A1440 | -9.5 | 0.15 | 0.75 | 1.390% |

Compose B transforms with the B1440-to-A1440 affine, and warp each raster once using nearest-neighbor sampling. Aligned observed counts were 20996, 19370, 17078 (A), and 20518, 19054, 17013 (B); small differences from native counts arise from resampling. The final evaluation region is the bounding rectangle of all six aligned observed masks: 232 x 184 = 42688 cells, 106.72 m². It is data-derived, not surveyed floor area. Conservative fusion uses no morphological cleanup in this corrected analysis.

## Corrected nine-combination results

All percentages use that common rectangle, except exact conflict which uses the number of overlapping observed cells as denominator. RF time remains unmeasured in this analysis.

| A samples | B samples | A coverage % | B coverage % | Union % | Fused known % | Unknown union % | B-only m² | Exact overlap conflict % |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|1440|1440|49.1848|48.0650|51.6492|50.0562|48.3508|2.6300|3.4933|
|1440|720|49.1848|44.6355|50.5974|49.2246|49.4026|1.5075|3.1760|
|1440|360|49.1848|39.8543|49.6861|48.3766|50.3139|0.5350|3.3276|
|720|1440|45.3757|48.0650|50.0586|48.5898|49.9414|4.9975|3.3857|
|720|720|45.3757|44.6355|48.3485|46.7438|51.6515|3.1725|3.8516|
|720|360|45.3757|39.8543|46.5494|45.2516|53.4506|1.2525|3.3551|
|360|1440|40.0066|48.0650|48.8475|47.6363|51.1525|9.4350|3.0877|
|360|720|40.0066|44.6355|46.1699|44.8651|53.8301|6.5775|3.3916|
|360|360|40.0066|39.8543|43.0636|41.9064|56.9364|3.2625|3.1449|

With A fixed at 1440, reducing B to 360 samples retains about 96.2% of baseline union coverage (49.6861/51.6492), but does not establish equivalent mapping accuracy or measured RF savings. The largest B-only area was 9.435 m² with A360/B1440; the largest union was 55.12 m² with A1440/B1440. The three inspected corrected overlays (1440/1440, 1440/720, 720/1440) showed substantial overlap and elimination of the alternating-row artifact. Exact conflicts and registration diagnostics are different metrics.

## Trajectory investigation and remaining technical scope

The archived bag contains 5045 A and 11106 B odometry messages, plus 459 A and 1119 B map-to-odometry transforms. Approximate aligned trajectory plots show substantial overlap and partially distinct paths, not a controlled split-area exploration experiment. The exploratory plot matched bag-arrival odometry times to nearest TF header times within 2 s; precise synchronization and ground truth were not verified. Do not claim simultaneous divide-and-conquer exploration. A recorded-data incremental leader-side map accumulation test is proposed, not completed. Actual B210-received scan integration, controlled complementary exploration, physical occlusion analysis, and RF measurements remain open.

## Archived analysis artifacts

- `experiments/nov26_resolution/scripts/analyze_multi_slam_corrected.py`
- `experiments/nov26_resolution/scripts/generate_paper_figures.py`
- `experiments/nov26_resolution/maps/*_final.pgm` and corresponding YAML
- `experiments/nov26_resolution/results/coverage_corrected/` (CSV, aligned, coverage and fused PNGs)
- `experiments/nov26_resolution/results/paper_figures/` (five PNG/PDF pairs)
- `experiments/nov26_resolution/results/trajectories/`

These artifacts have been synchronized to the repository. Generated replay bags remain local and reproducible.

## Method for resolution comparisons

The metrics of interest are:

```text
C_A       = |K_A intersect E| / |E|
C_B       = |K_B intersect E| / |E|
C_union   = |(K_A union K_B) intersect E| / |E|
C_B_added = |(K_B minus K_A) intersect E| / |E|
U         = 1 - C_union
```

Where `K_A` and `K_B` are known (free or occupied) occupancy cells in a common reference grid and `E` is a fixed evaluation region. If the fusion marks conflicting observed cells unknown, separately report `C_fused`.

**Remaining validation:** independent map accuracy, exact timestamp synchronization, repeatability at matched replay rates, and verified RF measurements. Earlier November 26 offline diagnostics and figures must not be confused with the November 26 replay results. The original baseline numbers above reflect the earlier classification-only correction and have not been recomputed with the newer raster convention.

