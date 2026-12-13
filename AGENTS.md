# GO2_Mini 开发与部署约定

## 开始前

- 先读 `README.md` 和 `docs/deployment.md`。
- 本项目目标是 Unitree Go2 的 **原生 ROS 2 Foxy** 环境；不要改成狗端 Jazzy Docker 部署。
- `mini_console.py` 是网页、HTTP API 和 ROS 2 控制节点的单文件入口；修改后要检查 Python 语法，并从页面 HTML 提取内嵌 JavaScript 执行 `node --check`。
- 文案、部署文档用中文；代码和代码注释用英文。

## 必须保留的行为

- HTTP 端口默认 `8000`，服务监听所有网卡；界面按当前需求不使用 token，只能放在狗的隔离 AP 或可信局域网。
- 首次音量默认 `10/10`。用户手动调节后保存在浏览器本地存储中。
- 固定语音 WAV 必须保存在 `sounds/` 并随部署复制；播放时只读取 WAV，不在狗端合成。
- 狗端不需要 CosyVoice、PyTorch、CUDA 或 Piper。CosyVoice3 只在开发机上可选地重合成音频。
- 运动控制应保留松手停车和 0.35 秒看门狗；网页加载本身不能发运动或动作命令。
- 前/左/后空翻按钮必须红色，并保留两次确认。

## 部署边界

- 每次重启控制台服务前，先确认机器狗空闲、没有导航或运动任务。
- 只覆盖 `/home/unitree/GO2_Mini/` 中本项目文件；不要覆盖或清理机器狗上的 `results/`、地图、照片、语音记录、设置或用户数据。
- 不要把 SSH/sudo/AP 密码、token 或机器专属密钥写入 Git。AP 密码只保存在目标机 `/etc/go2-ap.env`，文件权限为 `0600`。
- 新机器的 ROS overlay 路径可能不同。先核对 Foxy、overlay 和 `unitree_api.msg.Request` 导入，再用部署脚本的第二个参数传入实际 overlay 路径。
- 冒烟检查只读网页和 API、检查 systemd 状态及 WAV 文件；不要用 HTTP 冒烟测试调用动作或摇杆接口。
- Unitree Sport/VUI API ID 可能随固件变化。改动作、音量或话题前先在目标狗核对 SDK、ROS 话题和固件版本。

## 音频变更

- 五条标准文案以 `README.md` 为准；第 3 条是“阿姨您慢点，请跟我到1号柜台办理。”
- WAV 格式为 mono、PCM16、22050 Hz。修改文案后用 `tools/synthesize_phrases.py` 在有 GPU 的开发机合成，检查格式和非空，再更新仓库和目标机。
- RTX 50 系列开发机使用 PyTorch CUDA 12.8（测试组合为 PyTorch 2.8.0+cu128）。合成时限制 CPU/内存，见 `docs/deployment.md`。
