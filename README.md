# External Temperature Climate

[![GitHub Release](https://img.shields.io/github/v/release/Walvez/home-assistant-external-temperature-climate)](https://github.com/Walvez/home-assistant-external-temperature-climate/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

一个 Home Assistant 自定义集成：保留原空调实体的控制能力，同时使用独立温度传感器提供真实室温，再把组合后的恒温器接入 Apple 家庭 / HomeKit。

当前实现已在 Home Assistant 2026.6 上进行实际验证。

`v1.1.1` 新增图形化配置、重新配置，并修复 HomePod Siri 以不同命令顺序相对调温时意外切换到自动模式的问题。

典型用途：

- 米家空调伴侣 2（例如 `lumi.acpartner.mcn02`）负责红外控制空调；
- 米家蓝牙温湿度计（例如 `miaomiaoce.sensor_ht.t2`）负责测量真实室温；
- Home Assistant 将两者组合成一个新的空调实体；
- HomeKit Bridge 只把新的组合实体添加到 Apple 家庭；
- iPhone、iPad、Apple Watch 和 HomePod Siri 可以控制开关、制冷/制热模式及目标温度。

> English summary: This integration wraps an existing Home Assistant climate
> entity and replaces its current room temperature with a separate sensor. It
> is intended for AC companions and infrared controllers exposed to Apple
> Home through HomeKit Bridge.

## 为什么 Apple 家庭总显示 21°C？

HomeKit 的恒温器模型需要两个不同的温度：

- **当前温度**：房间现在多少度；
- **目标温度**：希望空调设定为多少度。

许多红外空调伴侣只能发送遥控指令，本身没有可靠温度计。某些集成为了满足恒温器的数据要求，会提供一个占位当前温度；导入 Apple 家庭后，便可能长期显示固定的 `21°C`。这个数字不是实际室温，而且通常无法通过调节目标温度改变。

本集成不会修改原设备，而是创建一个代理恒温器：

```text
外部蓝牙温度计 ── 当前室温 ──┐
                             ├─ 新恒温器 ── HomeKit Bridge ── Apple 家庭
原空调实体 ── 模式/目标温度 ─┘
        ↑
        └──────── 所有控制命令回传到真实空调实体
```

因此 Apple 家庭看到的是温度计的真实室温，而开关、模式、风速、摆风和目标温度仍由原空调实体执行。

## 重要修复：温度界面变化，但实体空调没反应

如果代理实体在处理 `climate.set_temperature` 时再次调用同一个 Home Assistant climate 服务，服务匹配过程可能重新选中代理自身，形成递归调用。表现为：

- Apple 家庭里的目标温度数字已经改变；
- 实体空调不响，也没有收到新的红外温度指令；
- 日志可能出现递归深度错误。

本项目对目标温度采用**直接调用原始 climate 实体**的方式，不重新进入同一个 climate 服务，从源头避免该问题。其他控制命令则延迟到当前服务调用结束后再转发。

## 前置条件

在安装本项目之前，Home Assistant 中必须已经存在：

1. 一个能够正常控制实体空调的 `climate.*` 实体；
2. 一个状态为数字温度的 `sensor.*` 实体。

请先在 Home Assistant 开发者工具中分别测试原始空调实体和温度传感器。本项目不能替代 Xiaomi Home 集成，也不能为尚未接入 Home Assistant 的设备完成发现或配网。

## 安装

### 方法一：HACS 自定义仓库

1. 打开 HACS。
2. 进入“集成”。
3. 右上角菜单选择“自定义存储库”。
4. 添加：

   ```text
   https://github.com/Walvez/home-assistant-external-temperature-climate
   ```

5. 类别选择“集成”。
6. 搜索并安装 **External Temperature Climate**。
7. 重启 Home Assistant。

这个项目是 HACS **自定义仓库**，不代表已经进入 HACS 默认商店。

### 方法二：手动安装

下载仓库后，将下面的整个文件夹复制到 Home Assistant：

```text
custom_components/external_temperature_climate
```

最终目录应为：

```text
/config/custom_components/external_temperature_climate/
├── __init__.py
├── climate.py
├── config_flow.py
├── const.py
├── coordinator.py
├── forwarding.py
├── manifest.json
├── model.py
├── strings.json
└── translations/
```

然后重启 Home Assistant。

## 配置

### 推荐：图形化配置

1. 打开 Home Assistant“设置” → “设备与服务”。
2. 点击“添加集成”。
3. 搜索并选择 **External Temperature Climate**。
4. 填写组合空调名称。
5. 选择实际控制空调的 `climate.*` 原始实体。
6. 选择提供真实室温的 `sensor.*` 温度实体。
7. 保持“调节温度时保留当前空调模式”开启，然后提交。

以后需要更换空调实体、温度计或开关 Siri 模式保护时，在“设备与服务”中打开该集成并选择“重新配置”，不需要编辑文件或重启 Home Assistant。

> 从旧版 YAML 配置迁移时，请先删除 YAML 中对应的
> `external_temperature_climate` 配置并重启 Home Assistant，再通过
> “添加集成”创建图形化配置。不要同时保留两种相同配置，否则会生成重复实体，
> HomeKit 和 Siri 也可能控制到错误对象。

### 兼容方式：YAML 配置

在 `/config/configuration.yaml` 中添加：

```yaml
climate:
  - platform: external_temperature_climate
    name: 卧室空调
    source_entity: climate.xiaomi_ac_companion
    temperature_sensor: sensor.bedroom_temperature
    preserve_mode_on_temperature: true
```

参数：

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `name` | 是 | 新生成的组合空调名称 |
| `source_entity` | 是 | 原始、能够实际控制空调的 climate 实体 |
| `temperature_sensor` | 是 | 提供真实室温的 sensor 实体 |
| `preserve_mode_on_temperature` | 否 | Siri 相对调温时保留当前模式，默认 `true` |

配置后执行：

1. “开发者工具” → “YAML” → 检查配置；
2. 重启 Home Assistant；
3. 在实体列表中找到新生成的 `climate.*` 实体；
4. 先在 Home Assistant 中测试开关、模式和目标温度；
5. 确认实体空调会响应，再配置 HomeKit。

## 米家空调伴侣 2 示例

设备型号示例：

- 空调伴侣：`lumi.acpartner.mcn02`
- 蓝牙温湿度计：`miaomiaoce.sensor_ht.t2`

实体 ID 由每个 Home Assistant 实例自行生成，**不要直接照抄别人的实体 ID**。可以在“设置” → “设备与服务” → “实体”中搜索设备并查看实际 ID。

示例：

```yaml
climate:
  - platform: external_temperature_climate
    name: 卧室空调
    source_entity: climate.bedroom_ac_companion
    temperature_sensor: sensor.bedroom_thermometer_temperature
```

## 添加到 Apple 家庭

### 推荐：HomeKit Bridge 只包含新实体

在 Home Assistant 中添加 **HomeKit Bridge**，筛选时只包含本项目生成的新空调实体。

务必**排除原始空调实体**，否则 Apple 家庭会出现两个空调：

- 原始空调可能继续显示错误或固定的当前温度；
- 新空调显示外部温度计的真实室温；
- Siri 可能因名称重复而调用错误设备或旧场景。

YAML 方式示例：

```yaml
homekit:
  - name: Xiaomi AC Bridge
    filter:
      include_entities:
        - climate.bedroom_air_conditioner
```

重新加载 HomeKit Bridge 后，在 Apple“家庭”App 中扫描 Home Assistant 提供的配对码。建议把设备命名为“卧室空调”，并确保米家 App、快捷指令和 Apple 家庭中没有同名旧场景。

## 摄氏度与华氏度

外部温度传感器与 Home Assistant 使用不同单位时，本集成会在摄氏度和华氏度之间转换。

如果 Home Assistant 或 Apple 家庭仍显示华氏度：

1. 打开 Home Assistant“设置” → “系统” → “常规”；
2. 将单位系统设为公制；
3. 确认温度传感器的 `unit_of_measurement` 是 `°C`；
4. 重新加载或重启 Home Assistant；
5. 必要时重新加载 HomeKit Bridge。

Apple 家庭的显示单位也可能受 iPhone 地区和温度单位设置影响。

## 故障排查

### Apple 家庭仍显示固定 21°C

- 确认 HomeKit Bridge 包含的是新代理实体，而不是原始空调实体；
- 在 Home Assistant 中检查新实体的“当前温度”是否与外部传感器一致；
- 确认 `temperature_sensor` 指向温度实体，而不是湿度、电量或设备本身；
- 重新加载 HomeKit Bridge。

### 界面温度变化，但空调没有响

- 先直接操作 `source_entity`，确认原始集成能实际改变空调温度；
- 查看新代理实体和原始实体的目标温度是否同步；
- 确认安装的是本项目 `v1.0.0` 或更高版本；
- 查看 Home Assistant 日志中是否有源实体不可用或米家云端错误。

本项目已经规避代理递归调用，但无法修复原始 Xiaomi Home 实体自身无法发送命令的问题。

### 出现两个空调或 Siri 调用错误对象

- 在 HomeKit Bridge 中排除原始空调实体；
- 删除 Apple 家庭中的旧桥接配件后重新配对；
- 检查 Apple 快捷指令和米家场景是否仍使用“空调”等同名短语；
- 优先使用明确名称，例如“卧室空调”。

### Siri 调高或调低温度时切换成自动模式

HomeKit/Siri 的相对调温指令有时会同时发送目标温度和一个“自动模式”命令，而且 HomePod 可能以任意顺序发送这两个命令。若两个命令都直接转发，实体空调就会在调温时意外从制冷或制热切换到自动模式。

`v1.1.1` 默认启用 `preserve_mode_on_temperature`：可疑的自动模式命令会等待 `0.5 秒`。无论温度命令在它之前还是之后到达，都会抑制这次附带的自动模式变化，只把目标温度发送给原空调实体。因此：

- “调高一度”“调低一度”等相对调温会保留当前制冷、制热或自动模式；
- “切换到制冷”“切换到制热”等明确模式命令仍会正常执行；
- 如果特定设备确实需要同时发送模式和温度，可在图形化“重新配置”中关闭该保护，或在 YAML 中设置 `preserve_mode_on_temperature: false`。

### Home Assistant 有除湿和送风，Apple 家庭只有三个模式

这是 HomeKit 恒温器的协议限制，不是本集成漏掉了模式。Apple 家庭的恒温器模式原生只支持关闭、制热、制冷和自动；Home Assistant 的除湿和送风无法作为两个独立模式出现在该恒温器的模式菜单中。

如果需要从 Apple 家庭调用除湿和送风，可以在 Home Assistant 中为这两个模式分别创建场景、脚本或模板开关，再单独桥接到 HomeKit。它们不能被添加为原生恒温器模式。

### 外部温度计离线

空调控制仍可继续使用，但当前室温会暂时为空。恢复温度传感器后，代理实体会自动刷新。

### 原始空调实体离线

代理实体会显示不可用，因为它不能绕过原始集成直接控制设备。

## 实现方式

源码按职责拆分：

- `model.py`：合并两个实体的状态并转换温度单位；
- `forwarding.py`：安全地把控制命令发送给原始 climate 实体；
- `coordinator.py`：协调 HomeKit/Siri 连续发送的模式与温度命令；
- `config_flow.py`：图形化添加和重新配置流程；
- `climate.py`：Home Assistant climate 平台、状态监听和 HomeKit 所需属性；
- `tests/`：覆盖状态组合、单位转换和递归转发回归测试。

核心数据规则：

| 新实体属性 | 数据来源 |
| --- | --- |
| 当前温度 | 外部 `temperature_sensor` |
| 目标温度 | 原始 `source_entity` |
| 开关与制冷/制热模式 | 原始 `source_entity` |
| 风速与摆风 | 原始 `source_entity` |
| 最低/最高温度与步长 | 原始 `source_entity` |

## 限制

- 仅支持已经表现为 Home Assistant `climate` 实体的空调控制器；
- 外部传感器必须提供可解析的数字温度；
- 空调伴侣使用红外控制时，Home Assistant 显示的状态可能无法确认实体空调是否被其他遥控器改变；
- 图形化配置与 YAML 均受支持，但同一组实体只能选择一种配置方式。

## License

[MIT](LICENSE)
