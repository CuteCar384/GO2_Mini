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
若 NetworkManager 中存在同 SSID 的客户端和 AP profile，脚本按 UUID 选择 AP profile，避免同名连接导致开机服务选错配置。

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

脚本会再次要求输入 `YES` 确认狗空闲，然后复制网页、CosyVoice 与 Edge TTS 两组共十段 WAV 和 systemd 文件，启用并重启控制台。它不会删除狗端其他目录或录音目录。
端口 8000 就绪后，脚本还会调用 `/api/volume` 将狗端扬声器设为最大音量（`level: 10`）；这不会触发运动或动作。

首次部署后可直接检查：

```bash
ssh unitree@<机器狗IP>
systemctl is-active go2-mini-foxy.service go2-ap-hotspot.service
curl -fsS http://127.0.0.1:8000/api/sounds
curl -fsS http://127.0.0.1:8000/api/actions
sha256sum /home/unitree/GO2_Mini/sounds/phrase_*.wav /home/unitree/GO2_Mini/sounds_edge/phrase_*.wav
```

手机连接该狗的 AP 后打开 `http://10.42.0.1:8000/`；维护电脑在同网段可打开 `http://<机器狗IP>:8000/`。页面没有 token 是当前产品要求，因此不要将端口转发到公网。

### 手工安装/更新

若不用脚本，先确保狗空闲，再复制以下文件到 `/home/unitree/GO2_Mini/`：`mini_console.py`、两个 `go2-*.service` 文件、`go2-ap-hotspot.sh`、`sounds/phrase_*.wav` 和 `sounds_edge/phrase_*.wav`。不要覆盖或删除已有的 `recordings/`。然后：

```bash
sudo install -m 644 go2-mini-foxy.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now go2-mini-foxy.service
sudo systemctl restart go2-mini-foxy.service
for _ in $(seq 1 20); do curl -fsS http://127.0.0.1:8000/api/sounds >/dev/null && break; sleep 0.5; done
curl -fsS -X POST -H 'Content-Type: application/json' \
  --data '{"level":10}' http://127.0.0.1:8000/api/volume
```

部署后确认接口返回成功；如果是手工安装，每次更新服务后也执行上面的音量设置。AP 密钥只首次配置，不随每次更新传输。

## 4. 录音播报和录音文件

松开录音按钮后，网页会把录音转成 mono、PCM16、22050 Hz WAV，先保存到狗端 `/home/unitree/GO2_Mini/recordings/recording_N.wav`，再立即播报。保存成功后会在固定播报列表中增加“录音N”按钮，可点选重播；录音旁的删除按钮只删除该录音，固定文案没有删除入口。编号从 1 开始，删除或重启后不会复用。每段录音受 2 MB 上限约束。

收集并纳入仓库的录音 WAV 时，在开发机运行：

```bash
./tools/pull_recordings_from_robot.sh <机器狗IP> [机器狗标识]
```

文件会按机器狗标识放进 `recordings/`；同名但内容不同的文件会报冲突，不会覆盖。收集后将 `recordings/**/*.wav` 与固定音频一起提交。

## 5. 浏览器录音麦克风

浏览器的麦克风 `getUserMedia` 要求安全上下文。手机直接打开 `http://10.42.0.1:8000/` 时，部分浏览器会拒绝麦克风；这不影响固定播报和摇杆控制。

电脑可使用 SSH 本地转发后从 localhost 打开：

```bash
ssh -L 8000:127.0.0.1:8000 unitree@<机器狗IP>
```

访问 `http://localhost:8000/`。Chrome 也可将可信 HTTP origin 加入 `chrome://flags/#unsafely-treat-insecure-origin-as-secure` 后重启浏览器；只对可信的狗端网络使用。

## 6. 固定语音音色和重合成（可选）

固定播报有两组离线 WAV：音色1是 CosyVoice3，音色2是 Edge TTS 云端音色；网页默认选择音色1，切换只影响五条固定文案，录音播放不受影响。普通部署不需要狗联网合成。需要重做音色2时，使用 [edge-tts](https://github.com/rany2/edge-tts) 在线合成并转成 WAV；无需 API token，默认音色为 `zh-CN-XiaoxiaoNeural`。

音色1使用本机 CosyVoice3 0.5B，RTX 5060 / PyTorch 2.8.0+cu128 上主模型运行在 CUDA，ONNX 文本前端可能回退 CPU。当前音色1第 4 条 WAV 按要求保留原文件；文字和音色2音频已加入“陌生来电”的停顿标点。

安装 PyTorch 时使用 CUDA 12.8 wheel。RTX 50 系列是 `sm_120`；测试中 PyTorch 2.3.1+cu121 不支持该架构。安装 CosyVoice 依赖后再运行 CUDA 安装命令一次，避免依赖解析把 CUDA 包降级。`pyworld` 构建前先装 NumPy 和 Cython，`openai-whisper` 构建需要 setuptools。

示例（仅在开发机创建隔离环境，不在机器狗上运行）：

```bash
CV_ROOT=/home/huang/GO2bags/results/tts_lab/CosyVoice
uv venv --python 3.12 "$CV_ROOT/.venv-cv3-gpu"
uv pip install --python "$CV_ROOT/.venv-cv3-gpu/bin/python" --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.tuna.tsinghua.edu.cn/simple torch==2.8.0 torchaudio==2.8.0
uv pip install --python "$CV_ROOT/.venv-cv3-gpu/bin/python" setuptools==80.9.0 numpy==1.26.4 cython
uv pip install --python "$CV_ROOT/.venv-cv3-gpu/bin/python" --no-build-isolation --index-url https://pypi.tuna.tsinghua.edu.cn/simple -r tools/synthesis-requirements.txt
uv pip install --python "$CV_ROOT/.venv-cv3-gpu/bin/python" --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.tuna.tsinghua.edu.cn/simple torch==2.8.0 torchaudio==2.8.0
```

用 CosyVoice3 模型目录、提示音频和本机 CosyVoice 源码路径运行脚本：

```bash
systemd-run --user --scope --quiet -p CPUQuota=200% -p MemoryMax=6G -- \
  taskset -c 0,1 nice -n 10 env \
  COSYVOICE_REPO="$CV_ROOT" \
  OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 \
  "$CV_ROOT/.venv-cv3-gpu/bin/python" tools/synthesize_phrases.py \
    --model-dir "$CV_ROOT/Fun-CosyVoice3-0.5B-2512" \
    --prompt-wav "$CV_ROOT/asset/zero_shot_prompt.wav"
```

Edge TTS 的五条音频可通过 `tools/synthesize_edge_phrases.py` 生成。CosyVoice 模型约 5 GB；运行时限制 CPU 为 2 核、显存使用率为 78%，并监控可用内存，避免在内存不足时继续加大进程上限。两组音频都要检查为 mono、PCM16、22050 Hz。不要提交模型权重、虚拟环境或缓存。

本机已下载的 CosyVoice 源码、Fun-CosyVoice3 模型权重和 CUDA 虚拟环境保留在 `results/tts_lab/CosyVoice/`，供后续快速合成复用；不要为了完成播报部署而删除它们，也不要将它们提交到 Git。只有合成后的 WAV 放入 GO2_Mini 仓库和机器狗。

## 7. 控制接口记录

网页由 `mini_console.py` 内嵌，不需要 Node 构建。ROS 2 发布使用 `unitree_api/msg/Request`：

| ROS 话题 | 用途 | 当前 API |
|---|---|---|
| `/api/sport/request` | 摇杆、动作、制动 | 移动 `1008`，参数 `x/y/z`；制动 `1003`；站立流程 `1004` 后 `1002` |
| `/api/audiohub/request` | 固定 WAV、录音播放 | 开始 `4001`，分块 `4003`，结束 `4002` |
| `/api/vui/request` | 狗端扬声器音量 | `1003`，JSON 参数 `{"volume": 0..10}` |

动作 ID：开心 `1020`、打招呼 `1016`、坐下 `1009`、趴下 `1005`、前空翻 `1030`、左空翻 `2041`、后空翻 `2043`。这些 ID 属于目标固件/Unitree API；换狗或升级固件后先核对，不要假定所有 Go2 软件版本都相同。

当前摇杆后端限制为 `vx=-0.6..1.6`、`vy=-0.6..0.6`、`wz=-1.4..1.4`，运动超 0.35 秒无更新时发制动。固定/录音 WAV 通过 AudioHub 分 16 KB 块发送；固定音频必须是 mono、16 bit、22050 Hz。HTTP 路由含 `/api/joy`、`/api/action`、`/api/sound`、`/api/volume`、`/api/talk`，仅音量和状态页面用于无动作冒烟检查。

## 8. 故障排查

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

## 9. 第二只狗部署记录（2026-12-13）

- 目标为 Ubuntu 20.04.5 + ROS 2 Foxy。默认 overlay 路径不存在；可用 Foxy overlay 为 `/home/unitree/unitree_ros2/cyclonedds_ws.host-foxy-backup/install/setup.bash`，`unitree_api.msg.Request` 导入成功。
- 目标原有 AP profile 为 `Go2-Stairs-5G`，本次保留该 profile，另设 Mini AP 为 `GO2_02`，5 GHz channel 36，IP `10.42.0.1`。把名称写入 `/etc/go2-ap-ssid` 可跨启动固定名称。
- 控制台服务已启用；GET `/` 返回 200，`/api/sounds` 和 `/api/actions` 返回完整数据；五段 WAV 校验和与仓库相同；默认音量 POST 10/10 返回成功。
- 部署期间没有调用动作或摇杆 API。新的 AP 脚本在 profile 已存在时会复用，以便 systemd 下次启动正常。
