# GO2_Mini

Unitree Go2 的轻量网页遥控和语音播报程序，运行在机器狗原生 **Ubuntu + ROS 2 Foxy** 上，不依赖 Jazzy Docker 容器。Web 服务监听 `8000`，目标是把同一套程序快速部署到另一只 Go2。

## 功能

- 双摇杆控制前后、横移和转向；速度上限是原 Mini 配置的两倍，松手停车，带 0.35 秒看门狗。
- 开心、打招呼、坐下、趴下、站立后进入平衡站立，以及前/左/后空翻。空翻按钮为红色并要求两次确认。
- 五条固定语音随仓库提供为 WAV；狗端直接播放，不在狗端合成。音量范围 0–10，首次默认 10/10（100%）。
- 按住录音并上传到狗端播放；手机横屏布局优先展示双摇杆，退出横屏可恢复竖屏。
- 可选 5 GHz Wi-Fi AP：首次选择未占用的 `GO2_01`、`GO2_02`……并在后续启动时保持该名称。
- systemd 开机启动网页服务和 AP 服务。

## 文件

| 路径 | 用途 |
|---|---|
| `mini_console.py` | Foxy ROS 2 节点、HTTP API、内嵌网页 |
| `sounds/phrase_1.wav`–`phrase_5.wav` | CosyVoice3 合成的固定播报音频，已包含在仓库 |
| `go2-mini-foxy.service` | 网页控制台 systemd 服务 |
| `go2-ap-hotspot.service`、`go2-ap-hotspot.sh` | NetworkManager 5 GHz AP 服务 |
| `tools/deploy_to_robot.sh` | 已完成首次 Foxy/AP 配置后的快速更新脚本 |
| `tools/synthesize_phrases.py` | 在带 NVIDIA GPU 的开发机上重新合成五条固定语音 |
| `docs/deployment.md` | 新机器狗首次部署、AP、录音和排错步骤 |
| `AGENTS.md` | 后续 AI/开发者修改与部署约定 |

## 快速部署

先按 [`docs/deployment.md`](docs/deployment.md) 在新狗确认原生 Foxy、Unitree ROS 2 overlay 和 AP 密钥配置。部署前确认狗空闲、没有运动任务，然后运行：

```bash
./tools/deploy_to_robot.sh <机器狗IP> [ROS-2-overlay-setup.bash]
```

部署后连接狗的 Wi-Fi，打开 `http://10.42.0.1:8000/`；也可访问 `http://<机器狗IP>:8000/`。本程序按需求不启用网页 token，建议只在狗的隔离 AP 或可信局域网使用，不要暴露到公网。

## 固定文案

1. 您好，欢迎光临！请问您办理什么业务？
2. 办理养老金业务智慧柜员机就能办，不用排队，我带您过去。
3. 阿姨您慢点，请跟我到1号柜台办理。
4. 给您提个醒，记住‘三不一多’：未知链接不点击、陌生来电不轻信、个人信息不透露、转账汇款多核实。
5. 您的业务办好了吧？请带好随身物品，欢迎下次光临。您慢走，有问题随时来问我。

固定播报支持音色1（CosyVoice）和音色2（Edge TTS），默认音色1。录音停止后会保存到狗端并加入播报列表，可重播或单条删除；固定文案不能删除。需要把机器狗录音纳入仓库时，运行 `tools/pull_recordings_from_robot.sh` 按机器狗标识收集 WAV，再提交到 Git。

> 不要将 SSH 密码、sudo 密码、AP 密码或访问 token 提交到仓库。AP 密码只放在机器狗的 `/etc/go2-ap.env`。
