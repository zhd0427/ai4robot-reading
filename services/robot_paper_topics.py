"""A workbench topic map, based on the IEEE T-RO scope and Modern Robotics."""
from dataclasses import dataclass
import re
import unicodedata


ALL_TOPICS = "全部方向"
TOPICS = {
    "机构与执行器": ("robot mechanism design", (
        "mechanism design", "robot design", "robot morphology", "actuator design", "soft actuator",
        "variable stiffness actuator", "series elastic actuator", "gripper design", "leg design",
        "机构设计", "执行器设计", "柔性驱动", "夹爪设计",
    )),
    "传感与感知": ("robot perception", (
        "robot perception", "visual perception", "tactile sensing", "force sensing", "depth estimation",
        "object detection", "pose estimation", "sensor fusion", "point cloud", "semantic segmentation",
        "机器人感知", "视觉感知", "触觉感知", "物体检测", "传感器融合", "点云",
    )),
    "定位与状态估计": ("robot state estimation", (
        "slam", "simultaneous localization and mapping", "state estimation", "robot localization",
        "visual odometry", "inertial odometry", "lidar odometry", "loop closure", "ego motion",
        "状态估计", "机器人定位", "视觉里程计", "回环检测", "定位建图",
    )),
    "运动建模与底层控制": ("robot motion control", (
        "robot control", "kinematics", "inverse dynamics", "robot dynamics", "motion control",
        "impedance control", "admittance control", "force control", "torque control", "whole body control",
        "motor control", "joint control", "motion tracking", "feedback control", "model predictive control",
        "motor driver", "hardware interface", "运动学", "动力学", "阻抗控制", "力矩控制", "伺服控制", "硬件接口",
    )),
    "任务与运动规划": ("robot motion planning", (
        "motion planning", "path planning", "trajectory planning", "task planning", "task and motion planning",
        "grasp planning", "obstacle avoidance", "robot navigation", "manipulation planning", "collision avoidance",
        "运动规划", "路径规划", "任务规划", "轨迹规划", "抓取规划", "机器人导航", "避障",
    )),
    "机器人学习": ("robot learning", (
        "robot learning", "imitation learning", "reinforcement learning", "behavior cloning", "behaviour cloning",
        "diffusion policy", "vision language action", "robot policy", "learning from demonstration",
        "机器人学习", "模仿学习", "强化学习", "扩散策略", "视觉语言动作", "从示范中学习",
    )),
    "系统与仿真": ("robot sim to real", (
        "sim to real", "sim2real", "domain randomization", "hardware in the loop", "robot middleware",
        "physics simulation", "physics engine", "robot simulation", "ros2 control", "system integration",
        "仿真到实机", "仿真迁移", "域随机化", "硬件在环", "机器人中间件", "系统集成",
    )),
}
PLATFORMS = {
    "机械臂": ("robot arm", "robotic arm", "manipulator", "franka panda", "ur5e", "机械臂"),
    "轮式／移动底盘": ("wheeled robot", "wheeled mobile robot", "mobile robot", "mobile manipulator",
                     "轮式机器人", "移动底盘", "移动操作机器人"),
    "足式机器人": ("quadruped", "quadrupedal", "legged robot", "bipedal robot", "四足机器人", "足式机器人"),
    "人形机器人": ("humanoid", "humanoid robot", "人形机器人"),
    "软体机器人": ("soft robot", "soft robotics", "软体机器人"),
    "飞行机器人": ("aerial robot", "unmanned aerial vehicle", "quadrotor", "drone", "无人机", "飞行机器人"),
    "水下机器人": ("underwater robot", "autonomous underwater vehicle", "水下机器人"),
}


def _clean(text):
    text = unicodedata.normalize("NFKC", text or "").casefold()
    return re.sub(r"[\s‐‑‒–—−_-]+", " ", text).strip()


def _compile(terms):
    patterns = []
    for term in terms:
        term = _clean(term)
        expression = re.escape(term)
        if term.isascii():
            expression = r"(?<![a-z0-9])" + expression + r"(?![a-z0-9])"
        patterns.append(re.compile(expression))
    return tuple(patterns)


TOPIC_PATTERNS = {label: _compile(terms) for label, (_, terms) in TOPICS.items()}
PLATFORM_PATTERNS = {label: _compile(terms) for label, terms in PLATFORMS.items()}


@dataclass(frozen=True)
class TopicMatch:
    label: str
    term: str
    source: str
    score: int


def _matches(patterns, title, abstract):
    matches = []
    for label, expressions in patterns.items():
        title_hits = [match[0] for pattern in expressions if (match := pattern.search(title))]
        abstract_hits = [match[0] for pattern in expressions if (match := pattern.search(abstract))]
        if title_hits or abstract_hits:
            term = (title_hits or abstract_hits)[0]
            matches.append(TopicMatch(label, term, "标题" if title_hits else "摘要",
                                      3 * len(title_hits) + len(abstract_hits)))
    return sorted(matches, key=lambda item: -item.score)


def classify(paper):
    title = _clean(paper.get("title"))
    abstract = _clean(paper.get("summary"))
    return _matches(TOPIC_PATTERNS, title, abstract), _matches(PLATFORM_PATTERNS, title, abstract)


def matches_topic(paper, topic):
    if topic == ALL_TOPICS:
        return True
    texts = (_clean(paper.get("title")), _clean(paper.get("summary")))
    return any(pattern.search(text) for pattern in TOPIC_PATTERNS.get(topic, ()) for text in texts)


def search_query(text, topic):
    return text.strip() or TOPICS.get(topic, ("robotics", ()))[0]


def abstract_excerpt(paper, matches):
    abstract = " ".join((paper.get("summary") or "").split())
    if not abstract:
        return ""
    terms = {item.term for item in matches if item.source == "摘要"}
    sentences = re.split(r"(?<=[.!?])\s+|(?<=[。！？])", abstract)
    sentence = next((s for s in sentences if any(term in _clean(s) for term in terms)), sentences[0])
    return (sentence[:230].rstrip() + "…") if len(sentence) > 230 else sentence
