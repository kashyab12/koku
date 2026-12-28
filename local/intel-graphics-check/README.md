# Intel Vulkan check at b038dd5

2026-12-27 availability — SKIP. Two inventories showed Apple M3 Max and AMD Radeon RX 9070 XT only. All 17 enabled EC2 regions queried successfully. Zero Intel GPU manufacturers among 746 regional GpuInfo records. See catalog.tsv for counts including repeat types across regions and an Annapurna Trainium3 entry. Catalog results do not prove capacity or Vulkan support. CPUs and training accelerators do not qualify. No resources launched or Intel measurements made.

[EC2 manufacturer field](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_GpuDeviceInfo.html)

~~~sh
for region in $(aws ec2 describe-regions --region us-east-1 --query 'Regions[].RegionName' --output text)
do
  echo "$region"
  aws ec2 describe-instance-types --region "$region" --query 'InstanceTypes[?GpuInfo].[InstanceType,GpuInfo.Gpus[].Manufacturer,GpuInfo.Gpus[].Name]' --output json || exit 1
done
~~~

## From driver root with Vulkan headers on CPATH

~~~sh
set -eu
b=$(mktemp -d)
d=local/intel-graphics-check
clang++ -std=c++20 -O2 -Wall -Wextra -Werror -DOFFLINE "$d/check.cpp" graphics/diff.cpp -o "$b/offline"
"$b/offline"
~~~

Apple Clang 21 with Khronos Vulkan-Headers v1.2.198 passed this and -O1 -fsanitize=address,undefined. Each printed "PASS offline policy and 1188 generated maps with CPU double only". Tests cover identification, skip versus failure, allocation policy, short outputs and comparison at 1×1, 257×129 and 1920×1080 against independent expected maps. The observed translation unit passed -fsyntax-only with an extern declaration replacing the generated shader header. No shader build, Vulkan link or dispatch here.

Continue on disposable Linux with Vulkan, Python 3 and glslangValidator. Also run the existing gpu-devices check separately on a single Intel GPU.

~~~sh
python3 "$d/observe.py" > "$b/observed.inc"
glslangValidator -V --target-env vulkan1.0 --vn tiles_spv -o "$b/tiles_spv.h" graphics/vulkan/diff.comp
clang++ -std=c++20 -O2 -I"$b" -Igraphics/vulkan "$d/check.cpp" graphics/diff.cpp -ldl -o "$b/intel"
"$b/intel"
~~~

Exit 77 requires successful initial enumeration without an Intel integrated or discrete GPU. Loader, enumeration, stream or correctness errors fail. Use a genuine ICD and known physical hardware. This checks the selected device only. The private build reports heaps, types and actual allocations for mapped coherent local inputs and mapped coherent cached output. Flags alone cannot establish unified physical RAM or zero-copy capture.

Each pattern uses four warmups and 40 samples per path, reversing order on alternate iterations. Nearest-rank p50 and p95 in microseconds include synchronized results. Resident omits upload, upload_resident repeats both uploads. Each map and trailing guard is verified. Repeated synthetic pairs can favor warm caches. No capture or end-to-end claims.
