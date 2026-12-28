"""Instrument the private build only. Pipe stdout to a fresh build directory."""
from pathlib import Path

source = (Path(__file__).resolve().parents[2] / 'graphics/vulkan/diff.cpp').read_text()
count = 'EnumeratePhysicalDevices(instance, &count, nullptr) != VK_SUCCESS || !count'
if source.count(count) != 1:
    raise SystemExit('Unexpected enumeration site')
source = source.replace(count, 'EnumeratePhysicalDevices(instance, &count, nullptr) != VK_SUCCESS) return false;\n        if (!count) audit::seen = true;\n        if (!count')
for site, hook in [
    ('for (auto kind :', 'audit::inventory(devices, GetPhysicalDeviceProperties);'),
    ('if (CreateDevice(gpu,', 'audit::select_gpu(gpu, GetPhysicalDeviceProperties);'),
    ('auto length = extent.width * extent.height * 4;\n                    return allocate',
     'audit::properties(memory);'),
    ('bytes += req.size;', 'audit::allocated(memory, i, req.size);'),
]:
    if source.count(site) != 1:
        raise SystemExit(f'Unexpected Vulkan instrumentation site {site!r}')
    source = source.replace(site, hook + '\n' + site)
print(source)
