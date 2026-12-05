# AI 智能伴侣

用 Python 和 Streamlit 搭建的本地聊天应用。通过 Ollama 的 OpenAI 兼容接口调用模型，支持自定义角色名称和性格、流式多轮对话，以及本地会话保存、恢复和删除。

## 启动

先安装并启动 Ollama。在仓库根目录运行：

```powershell
python -m pip install -r requirements.txt
ollama pull deepseek-r1:1.5b
python -m streamlit run "ai智能伴侣.py"
```

默认连接 `http://localhost:11434/v1`。可设置 `OLLAMA_MODEL` 切换应用使用的模型。聊天记录保存在本机的 `sessions/` 目录。

## 本地推理评测

评测脚本用固定题集比较模型在首个可见文本延迟、总耗时、生成速度等指标上的表现。示例：

```powershell
ollama pull qwen2.5:3b
python run_local_experiment.py --models deepseek-r1:1.5b qwen2.5:3b --repeats 3 --warmups 1
```

实验设置和结果字段见[本地模型推理实验说明](本地模型推理实验说明.md)。脚本把结果写入本机的 `experiment_results/` 目录。
