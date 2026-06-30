# 绯雪 (Feixue / TaiDaoNv) VRM 管线

将鸣潮（Wuthering Waves）角色**绯雪**的游戏模型转换为 VRM 1.0，装入 N.E.K.O 桌宠系统。

## 效果

| 项目 | 状态 |
|---|---|
| VRM 版本 | 1.0 ✅ |
| Humanoid 骨骼 | 52/52（含全手指）✅ |
| 面部表情 | 18 个 preset（blink · 5 viseme · 6 情绪 · look-at）✅ |
| 物理弹簧链 | 60 条（头发 · 裙摆 · 飘带/绶带 · 胸）✅ |
| 鼠标跟随 | ✅ |

## 依赖

| 工具 | 版本 | 说明 |
|---|---|---|
| Blender | 5.1 | 安装目录 `D:\Blender\` |
| VRM Addon for Blender | 4.3.0 | Blender 扩展市场安装 |
| io_scene_ueformat | — | Blender 扩展市场安装 |
| FModel | — | 用于从游戏 pak 提取资产 |

## 资产准备（FModel）

打开 FModel，加载鸣潮游戏目录，导出以下路径的资产（Export → raw `.uemodel` + textures）：

```
Client/Content/Aki/Character/Role/FemaleXL/TaiDaoNv/R2T1TaidaonvMd10011/Model/
  ├── R2T1TaidaonvMd10011.uemodel       ← 主模型
  ├── MI_R2T1TaidaonvMd10011*.json      ← 材质
  └── T_R2T1TaidaonvMd10011*_D.png     ← 漫反射贴图 (_N 法线可选)
```

导出目录路径默认写入脚本的 `WUWA` 变量，按需修改。

## 运行

```bat
D:\Blender\blender.exe --background --factory-startup --python tools\feixue_to_vrm.py
```

输出文件：`model-packs/wuwa-feixue/feixue.vrm`（约 80 MB）

生成后复制到 N.E.K.O：

```bat
copy model-packs\wuwa-feixue\feixue.vrm static\vrm\feixue.vrm
```

## 安装到 N.E.K.O

1. 将 `feixue.vrm` 复制到 `static/vrm/`（已在 `configs/feixue_emotion.json` 注册情感映射）
2. 打开 N.E.K.O → 进阶设置 → 模型管理 → 选择 VRM → 切换到 feixue
3. 或直接修改 `%LOCALAPPDATA%\N.E.K.O\config\characters.json`，将 `model_type` 设为 `live3d`，`vrm.model_path` 设为 `/static/vrm/feixue.vrm`

## 版权说明

`feixue.vrm` 包含从鸣潮游戏中提取的 3D 资产，版权归 KURO GAMES 所有，**仅供个人学习使用，请勿二次分发**。本仓库不托管该文件，请自行按上述步骤生成。

## 骨骼映射（Bip001 → VRM humanoid）

| VRM | Bip001 骨骼 |
|---|---|
| hips | Bip001Pelvis |
| spine/chest/upperChest | Bip001Spine / Spine1 / Spine2 |
| neck / head | Bip001Neck / Bip001Head |
| leftShoulder→leftHand | Bip001LClavicle → LHand |
| fingers (L/R) | Bip001{L,R}Finger0(01/02) … Finger4(41/42) |
| leftUpperLeg→leftToes | Bip001LThigh → LToe0 |

## 表情映射（WuWa morph → VRM preset）

| VRM preset | WuWa shape key |
|---|---|
| blink | E_Close / E_Close_R / E_Close_L |
| aa | M_A |
| oh | M_O |
| happy | M_Smile_R/L · E_Smile_R/L · B_Happy · B_Cheerful |
| angry | M_Anger · E_Anger_R/L · B_Anger_R/L |
| sad | E_Sad_R/L · B_Sad_R/L · M_Ennui_R/L |
| surprised | M_O · E_Stare_R/L · B_Up_Add_R/L |
