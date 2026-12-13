# 新机器狗部署指南

## 1. 确认目标环境

通过维护电脑 SSH 登录目标 Go2。以下示例假设用户名为 `unitree`；凭据只在终端交互输入，不要写进命令历史、脚本或仓库。

```bash
ssh unitree@<机器狗IP>
ls /opt/ros/foxy/setup.bash
ls /home/unitree/unitree_ros2/cyclonedds_ws/install/setup.bash
nmcli device status
```

机器狗需要原生 Ubuntu/ROS 2 Foxy、Unitree ROS 2 overlay，以及支持 AP 模式的无线网卡（示例接口 `wlan0`）。本项目不使用狗端 Docker Jazzy。部署脚本会验证 `unitree_api.msg.Request` 可导入，并把 overlay 路径写入目标 systemd 服务；路径不是默认值时，把实际 `setup.bash` 路径作为脚本第二个参数传入。

本次新狗的 Foxy overlay 位于 `/home/unitree/unitree_ros2/cyclonedds_ws.host-foxy-backup/install/setup.bash`，默认 overlay 路径不存在；该 overlay 的 `unitree_api.msg.Request` 导入已验证可用。同类机器可直接运行：

```bash
./tools/deploy_to_robot.sh <机器狗IP> /home/unitree/unitree_ros2/cyclonedds_ws.host-foxy-backup/install/setup.bash
```

## 2. 安装可选 5 GHz AP

`go2-ap-hotspot.sh` 通过 NetworkManager 创建 5 GHz、channel 36 的热点。首次会从未占用名称中选 `GO2_01`、`GO2_02`……并写入 `/etc/go2-ap-ssid`，之后重启沿用该名称；profile 已存在时会复用，不重复创建。NetworkManager shared 模式通常为狗分配 `10.42.0.1`；部署后以目标机实际地址为准。

先在目标机安全配置 AP 密码。不要把真实密码粘进 Git 仓库或部署脚本：

```bash
sudo install -m 600 /dev/null /etc/go2-ap.env
sudoedit /etc/go2-ap.env
```

在编辑器中填写：

```ini
GO2_AP_PASSWORD=<在本机输入 AP 密码>
GO2_AP_IFACE=wlan0
```

保存后检查权限为 `600`。再安装并启用 AP 服务：

```bash
sudo install -m 644 go2-ap-hotspot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now go2-ap-hotspot.service
systemctl is-active go2-ap-hotspot.service
nmcli connection show --active
ip -4 addr show wlan0
```

如果网卡名不是 `wlan0`，把实际名称写入 `GO2_AP_IFACE`。部署第二只狗时，可将 `GO2_02` 写入 `/etc/go2-ap-ssid`，为两台机器分配不同名称。该文件是机器本地状态，不要放入仓库。本次新狗已使用 `GO2_02`、5 GHz channel 36，原有其他 NetworkManager profiles 保留。

## 3. 部署网页控制台

在维护电脑的仓库根目录执行：

```bash
./tools/deploy_to_robot.sh <机器狗IP> [ROS-2-overlay-setup.bash]
```

脚本会再次要求输入 `YES` 确认狗空闲，然后复制网页、五段 WAV 和 systemd 文件，启用并重启控制台。它不会删除狗端其他目录。

首次部署后可直接检查：

```bash
ssh unitree@<机器狗IP>
systemctl is-active go2-mini-foxy.service go2-ap-hotspot.service
curl -fsS http://127.0.0.1:8000/api/sounds
curl -fsS http://127.0.0.1:8000/api/actions
sha256sum /home/unitree/GO2_Mini/sounds/phrase_*.wav
```

手机连接该狗的 AP 后打开 `http://10.42.0.1:8000/`；维护电脑在同网段可打开 `http://<机器狗IP>:8000/`。页面没有 token 是当前产品要求，因此不要将端口转发到公网。

### 手工安装/更新

若不用脚本，先确保狗空闲，再复制以下文件到 `/home/unitree/GO2_Mini/`：`mini_console.py`、两个 `go2-*.service` 文件、`go2-ap-hotspot.sh` 和 `sounds/phrase_*.wav`。然后：

```bash
sudo install -m 644 go2-mini-foxy.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now go2-mini-foxy.service
sudo systemctl restart go2-mini-foxy.service
```

AP 密钥只首次配置，不随每次更新传输。

## 4. 浏览器录音

浏览器的麦克风 `getUserMedia` 要求安全上下文。手机直接打开 `http://10.42.0.1:8000/` 时，部分浏览器会拒绝麦克风；这不影响固定播报和摇杆控制。

电脑可使用 SSH 本地转发后从 localhost 打开：

```bash
ssh -L 8000:127.0.0.1:8000 unitree@<机器狗IP>
```

访问 `http://localhost:8000/`。Chrome 也可将可信 HTTP origin 加入 `chrome://flags/#unsafely-treat-insecure-origin-as-secure` 后重启浏览器；只对可信的狗端网络使用。

## 5. 重新合成固定语音（可选）

普通部署不需要 CosyVoice 或 GPU：仓库已包含五段 WAV。只有修改文案或音色时才在开发机重合成。测试环境为 RTX 5060、PyTorch 2.8.0+cu128、CosyVoice3 0.5B；主模型在 CUDA 上运行，ONNX 文本前端可能回退 CPU，且不需要 token。

安装 PyTorch 时使用 CUDA 12.8 wheel。RTX 50 系列是 `sm_120`；测试中 PyTorch 2.3.1+cu121 不支持该架构。安装 CosyVoice 依赖后再运行 CUDA 安装命令一次，避免依赖解析把 CUDA 包降级。`pyworld` 构建前先装 NumPy 和 Cython，`openai-whisper` 构建需要 setuptools。

示例（仅在开发机创建隔离环境，不在机器狗上运行）：

```bash
uv venv --python 3.12 .venv-cv3
uv pip install --python .venv-cv3/bin/python --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.tuna.tsinghua.edu.cn/simple torch==2.8.0 torchaudio==2.8.0
uv pip install --python .venv-cv3/bin/python setuptools==80.9.0 numpy==1.26.4 cython
uv pip install --python .venv-cv3/bin/python --no-build-isolation --index-url https://pypi.tuna.tsinghua.edu.cn/simple -r tools/synthesis-requirements.txt
uv pip install --python .venv-cv3/bin/python --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.tuna.tsinghua.edu.cn/simple torch==2.8.0 torchaudio==2.8.0
```

用 CosyVoice3 模型目录、提示音频和本机 CosyVoice 源码路径运行脚本：

```bash
systemd-run --user --scope --quiet -p CPUQuota=200% -p MemoryMax=6G -- \
  taskset -c 0,1 nice -n 10 env \
  COSYVOICE_REPO=/path/to/CosyVoice \
  OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  .venv-cv3/bin/python tools/synthesize_phrases.py \
    --model-dir /path/to/Fun-CosyVoice3-0.5B-2512 \
    --prompt-wav /path/to/CosyVoice/asset/zero_shot_prompt.wav
```

模型约 5 GB；首次准备时确认磁盘余量。运行中 CPU 限制为 2 核、PyTorch 使用率限制为 78% 显存；测试 RTX 5060 生成五条语音约半分钟，实时率约 0.6–0.9。完成后确认五个 WAV 为 mono、PCM16、22050 Hz，再提交/部署。不要提交模型权重、虚拟环境或缓存。

## 6. 控制接口记录

网页由 `mini_console.py` 内嵌，不需要 Node 构建。ROS 2 发布使用 `unitree_api/msg/Request`：

| ROS 话题 | 用途 | 当前 API |
|---|---|---|
| `/api/sport/request` | 摇杆、动作、制动 | 移动 `1008`，参数 `x/y/z`；制动 `1003`；站立流程 `1004` 后 `1002` |
| `/api/audiohub/request` | 固定 WAV、录音播放 | 开始 `4001`，分块 `4003`，结束 `4002` |
| `/api/vui/request` | 狗端扬声器音量 | `1003`，JSON 参数 `{"volume": 0..10}` |

动作 ID：开心 `1020`、打招呼 `1016`、坐下 `1009`、趴下 `1005`、前空翻 `1030`、左空翻 `2041`、后空翻 `2043`。这些 ID 属于目标固件/Unitree API；换狗或升级固件后先核对，不要假定所有 Go2 软件版本都相同。

当前摇杆后端限制为 `vx=-0.6..1.6`、`vy=-0.6..0.6`、`wz=-1.4..1.4`，运动超 0.35 秒无更新时发制动。固定/录音 WAV 通过 AudioHub 分 16 KB 块发送；固定音频必须是 mono、16 bit、22050 Hz。HTTP 路由含 `/api/joy`、`/api/action`、`/api/sound`、`/api/volume`、`/api/talk`，仅音量和状态页面用于无动作冒烟检查。

## 7. 故障排查

| 现象 | 检查 |
|---|---|
| 服务启动失败 | `journalctl -u go2-mini-foxy.service -n 80 --no-pager`；确认 `/opt/ros/foxy/setup.bash` 和 Unitree overlay 路径正确 |
| AP 服务失败 | `journalctl -u go2-ap-hotspot.service -n 80 --no-pager`；确认 `/etc/go2-ap.env` 存在且权限为 600、网卡支持 5 GHz AP |
| 手机打不开页面 | 检查两个 systemd 服务、狗端 AP 地址和 `curl http://127.0.0.1:8000/`；确认手机连接目标 AP |
| 手机麦克风不可用 | HTTP 局域网不是安全上下文；使用 SSH localhost 转发或可信浏览器设置 |
| GPU 提示架构不支持 | 核对 `torch.__version__` 是 `2.8.0+cu128` 且 `torch.cuda.is_available()` 为真；不要用旧 cu121 wheel |
| CosyVoice 显示 ONNX CUDA provider 不可用 | 文本前端会回退 CPU；这不代表主 TTS 模型没用 GPU。检查合成日志中的 CUDA 设备行 |
| 音量滑块工作但听感不变 | 检查 `/api/volume`、狗端 ROS VUI 请求话题 `/api/vui/request` 与 `api_id=1003`，并确认目标固件支持该接口 |

部署/重启只检查 GET API；不要为验证动作调用动作 POST。要听音频时由操作者在狗周围确认安全后点选播报。

## 8. 第二只狗部署记录（2026-12-13）

- 目标为 Ubuntu 20.04.5 + ROS 2 Foxy。默认 overlay 路径不存在；可用 Foxy overlay 为 `/home/unitree/unitree_ros2/cyclonedds_ws.host-foxy-backup/install/setup.bash`，`unitree_api.msg.Request` 导入成功。
- 目标原有 AP profile 为 `Go2-Stairs-5G`，本次保留该 profile，另设 Mini AP 为 `GO2_02`，5 GHz channel 36，IP `10.42.0.1`。把名称写入 `/etc/go2-ap-ssid` 可跨启动固定名称。
- 控制台服务已启用；GET `/` 返回 200，`/api/sounds` 和 `/api/actions` 返回完整数据；五段 WAV 校验和与仓库相同；默认音量 POST 10/10 返回成功。
- 部署期间没有调用动作或摇杆 API。新的 AP 脚本在 profile 已存在时会复用，以便 systemd 下次启动正常。
