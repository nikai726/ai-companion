z# 本地模型推理对比实验

本目录中的 `run_local_experiment.py` 在固定题集上运行 Ollama 本地模型，记录生成内容、首字延迟、总耗时、服务端 token 数和生成速度。结果按实验编号单独保存，便于复查和比较。

## 运行要求

1. 已安装并启动 Ollama，且已下载待测模型。
2. Python 3.9 或更新版本（只使用标准库）。
3. Ollama 默认监听 `http://localhost:11434`；可用 `--base-url` 或 `OLLAMA_BASE_URL` 修改。

## 示例

在仓库根目录运行以下命令。

```powershell
ollama pull deepseek-r1:1.5b
ollama pull qwen2.5:3b
python benchmarks/run_local_experiment.py --models deepseek-r1:1.5b qwen2.5:3b --repeats 3 --warmups 1
```

如需冷启动测试，可将 `--keep-alive 0`，并在报告中说明。默认 `5m` 会让模型保持加载，测得的主要是热运行表现。每轮使用温度 0 和固定 seed；这能减少随机性，但不同模型间输出质量仍需人工评价。

## 输出

每次运行在 `benchmarks/experiment_results/<实验编号>/` 创建：

- `config.json`：题集路径、模型列表、采样参数和实验设置。
- `results.csv`：适合 Excel 分析的逐题逐次结果。
- `results.jsonl`：保留完整原始结果的逐行 JSON。
- `summary.json`：每个模型的平均耗时、首字延迟和生成速度。

题目保存在 [benchmark_cases.json](benchmark_cases.json)。为了保持实验可比，修改题目后请另存新版本，并记录题集版本。建议实验记录另外注明 CPU/GPU、内存、操作系统、Ollama 版本和各模型量化标签；同一轮比较尽量使用同一台机器、相同设置，并交替模型运行顺序以降低热状态偏差。

生成速度和 token 计数来自 Ollama 服务端返回值。模型回答质量不由脚本自动判分，推荐按正确性、指令遵循、完整性做盲评。
