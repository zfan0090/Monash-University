# Bitcoin OTC 评分数据处理 / Processed rating data

## 先打开哪个文件？

- `bitcoin_main_sample.csv`：主分析候选样本，每行同时具有局部与其他来源历史评价。R 回归读入这个文件。
- `bitcoin_all_processed.csv`：保留全部原始记录并添加历史变量，便于检查筛选过程。
- `sample_flow.csv`：样本筛选数量。
- `descriptive_statistics.csv`：主样本数值变量描述统计；ID 的统计值没有经济含义。
- `variable_dictionary.csv`：中英文变量字典。
- `process_data.py`：从原始四列文件重建所有处理结果，依赖 Python、pandas、numpy。
- `run_models.R`：使用处理好的主样本估计三个回归，依赖 data.table、fixest。已提供脚本，尚未执行回归。
- `validation.json`：数据指纹、处理数量、时间范围及核查信息。

## 核心定义 / Definitions

观察单位是一条有向评分 i -> j。当前评分 rating 是主要因变量；negative 是负向评分指示变量。
所有历史变量仅使用 timestamp 严格小于当前时间的记录。同时间戳记录先整体计算特征，再整体更新历史。
使用全部可用事前历史，不设滚动窗口。原始 timestamp 的小数保留；date_utc 仅显示到秒，不参与排序和先后判断。

局部来源 k 必须同时满足：i 在当前记录前给过 k 正向评分；k 在当前记录前评价过 j。
local_mean 是这些 k 对 j 的等权平均评分。outside_mean 是其他事前评分者对 j 的平均评分。
两组来源不重叠。outside 包括 i 从未评价过或给过非正向评分的来源，并不意味着确定的“陌生人”或“不可信的人”。
disagreement = local_mean - outside_mean。没有来源时平均值留空，不填零。
加权局部评价使用事前正向 r_ik 作为权重，仅供额外检验，不表示评分与信息精度成比例。

## 如何在 R 中运行 / R workflow

1. 解压整个文件夹。
2. 如需要，安装 `data.table` 和 `fixest`。
3. 打开并运行 `run_models.R`，选择 `bitcoin_main_sample.csv`。
4. 脚本会递归移除评分者、目标或月份固定效应中的单例，并在共同样本上估计三个模型。
5. 回归结果保存到所选 CSV 的同一文件夹。保留 R 的共线变量或标准误提示并检查。

## 如何复现数据处理 / Python workflow

`python process_data.py path/to/original.csv output_folder`

原始 CSV 必须是无表头的 source,target,rating,timestamp 四列。
代码会在发现缺失、非有限值、自我评分、重复有向用户对等情况时停止，而不是静默删除或猜测。
输出 CSV 是固定的计算结果；在 Excel 中修改某个输入不会自动重算网络特征，需重新运行处理脚本。
Excel 可直接打开 UTF-8 BOM CSV；用于回归时建议直接读入，避免手动另存导致时间戳精度损失。

## 解释边界 / Interpretation

这些是按记录时间构造的历史特征，尚未验证平台修改/删除评价是否完整保留。
主样本只包含已有两类来源的评分，不代表所有新人。
回归候选样本不等于最终固定效应估计样本。
关联不等于社会学习的因果影响；私人信息、实际接触和真实交易均未观察。
未估计回归，不报告显著性或机制成立结论。

来源：用户上传的 022df39a-e629-4ce5-82e4-1d71d3d3ab68.csv。
原始文件未修改；输出是用于分析的派生文件。文件哈希见 validation.json。
