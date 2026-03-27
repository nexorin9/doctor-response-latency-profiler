#!/usr/bin/env python3
"""
HIS操作日志模拟数据生成器
生成脱敏的模拟HIS操作日志CSV文件，用于开发和测试
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os

# 设置随机种子确保可复现
np.random.seed(42)
random.seed(42)

# 科室配置
DEPARTMENTS = [
    "DEPT01",  # 心内科
    "DEPT02",  # 呼吸内科
    "DEPT03",  # 消化内科
    "DEPT04",  # 神经内科
    "DEPT05",  # 肾内科
    "DEPT06",  # 普外科
    "DEPT07",  # 骨科
    "DEPT08",  # 妇产科
    "DEPT09",  # 儿科
    "DEPT10",  # ICU
]

# 医生配置：每个科室2名医生
DOCTORS_PER_DEPT = 2
DOCTORS = []
for dept in DEPARTMENTS:
    for i in range(1, DOCTORS_PER_DEPT + 1):
        DOCTORS.append({
            "doctor_id": f"D{dept[4:]}{i:02d}",  # D0101, D0102, ...
            "department": dept,
            "name": f"医生{i}",
            "years_employed": random.randint(1, 20)
        })

# 操作类型及其正常时延参数 (分钟)
# 格式：(正常均值, 正常标准差, 异常均值, 异常标准差, 异常比例)
OPERATION_LATENCY_PARAMS = {
    "order_create": (15, 8, 90, 30, 0.08),      # 开医嘱到计费确认
    "progress_note": (480, 240, 1440, 480, 0.12), # 患者入院到病程记录
    "consult_response": (60, 30, 360, 120, 0.10), # 会诊请求到响应
    "discharge_summary": (240, 120, 1440, 480, 0.15), # 出院到出院小结
}

# 时间范围
START_DATE = datetime(2026, 1, 1)
END_DATE = datetime(2026, 3, 31)
DAYS = 120  # 增加天数以生成10000+条记录


def get_time_distribution(n, date_offset):
    """
    生成符合医院工作时间分布的时间戳
    白天(8-18点)密集，夜间稀疏
    """
    times = []
    for _ in range(n):
        day_minutes = np.random.beta(2, 1) * 14 * 60  # 偏向白天
        hour = int(day_minutes // 60)
        minute = int(day_minutes % 60)
        second = random.randint(0, 59)

        base_date = START_DATE + timedelta(days=date_offset)
        op_time = base_date.replace(hour=8 + hour, minute=minute, second=second)
        times.append(op_time)
    return times


def generate_operation_record(doctor, date_offset, op_type):
    """生成单条操作记录"""
    base_time = get_time_distribution(1, date_offset)[0]

    params = OPERATION_LATENCY_PARAMS[op_type]
    is_abnormal = random.random() < params[4]

    if is_abnormal:
        latency_minutes = max(1, int(np.random.normal(params[2], params[3])))
    else:
        latency_minutes = max(1, int(np.random.normal(params[0], params[1])))

    related_time = base_time + timedelta(minutes=latency_minutes)

    # 生成患者ID
    patient_id = f"P{random.randint(1, 5000):06d}"

    return {
        "record_id": f"R{random.randint(1, 999999):08d}",
        "patient_id": patient_id,
        "doctor_id": doctor["doctor_id"],
        "department": doctor["department"],
        "operation_type": op_type,
        "operation_time": base_time.strftime("%Y-%m-%d %H:%M:%S"),
        "related_time": related_time.strftime("%Y-%m-%d %H:%M:%S"),
        "latency_minutes": latency_minutes,
        "is_abnormal": is_abnormal,
    }


def generate_his_operations():
    """生成HIS操作日志"""
    records = []

    # 每个医生每天生成不同类型操作
    # 90天 × 10科室 × 2医生 = 1800 医生天
    # 每天每个医生约3-6条记录
    for dept in DEPARTMENTS:
        dept_doctors = [d for d in DOCTORS if d["department"] == dept]

        for date_offset in range(DAYS):
            for doctor in dept_doctors:
                # 每天每个医生生成约5条记录（覆盖不同操作类型）
                num_ops = random.randint(4, 7)
                op_types = list(OPERATION_LATENCY_PARAMS.keys())

                for _ in range(num_ops):
                    op_type = random.choice(op_types)
                    record = generate_operation_record(doctor, date_offset, op_type)
                    records.append(record)

    df = pd.DataFrame(records)

    # 按时间排序
    df = df.sort_values("operation_time").reset_index(drop=True)

    # 确保至少有5000条记录
    print(f"Generated {len(df)} operation records")

    return df


def generate_doctor_info():
    """生成医生信息表"""
    return pd.DataFrame(DOCTORS)


def main():
    # 获取data目录路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = script_dir

    print("Generating mock HIS data...")

    # 生成操作日志
    print("Generating HIS operations...")
    ops_df = generate_his_operations()
    ops_path = os.path.join(data_dir, "his_operations.csv")
    ops_df.to_csv(ops_path, index=False, encoding="utf-8-sig")
    print(f"  Saved to: {ops_path}")

    # 生成医生信息
    print("Generating doctor info...")
    doc_df = generate_doctor_info()
    doc_path = os.path.join(data_dir, "doctor_info.csv")
    doc_df.to_csv(doc_path, index=False, encoding="utf-8-sig")
    print(f"  Saved to: {doc_path}")

    # 打印统计信息
    print("\n=== Data Statistics ===")
    print(f"Total operations: {len(ops_df)}")
    print(f"Total doctors: {len(doc_df)}")
    print(f"Departments: {len(DEPARTMENTS)}")
    print(f"\nOperations by type:")
    for op_type, count in ops_df["operation_type"].value_counts().items():
        print(f"  {op_type}: {count}")
    print(f"\nAbnormal rate: {ops_df['is_abnormal'].mean():.2%}")
    print(f"\nLatency statistics (minutes):")
    print(ops_df.groupby("operation_type")["latency_minutes"].describe().round(1))


if __name__ == "__main__":
    main()
