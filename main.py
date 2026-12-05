"""占星骰子：本地解读版。

掷出「行星-星座-宫位」三骰，解读完全由本地知识库生成，不调用 AI。
每个维度独立成篇，再合起来给组合解读与行动建议。
"""
from __future__ import annotations

import random
from typing import Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .buttons import build_keyboard, is_own_button, send_with_buttons
from .zhanxing_deep import (
    ELEMENT_HINT,
    HOUSES_DEEP,
    PLANETS_DEEP,
    ZODIAC_DEEP,
)

PLANETS = list(PLANETS_DEEP.keys())
ZODIAC_SIGNS = list(ZODIAC_DEEP.keys())
HOUSES = list(HOUSES_DEEP.keys())

# 宫位在骰面上的显示名（带领域提示）
HOUSE_LABEL = {
    "第1宫": "第1宫(自我)",
    "第2宫": "第2宫(财富)",
    "第3宫": "第3宫(沟通)",
    "第4宫": "第4宫(家庭)",
    "第5宫": "第5宫(创造)",
    "第6宫": "第6宫(健康)",
    "第7宫": "第7宫(关系)",
    "第8宫": "第8宫(蜕变)",
    "第9宫": "第9宫(探索)",
    "第10宫": "第10宫(事业)",
    "第11宫": "第11宫(社群)",
    "第12宫": "第12宫(潜意识)",
}

# 默认按钮：再掷一次、查符号、或让机器人细解
DEFAULT_BUTTONS = [
    {
        "__template_key": "button",
        "id": "again",
        "label": "再掷一次",
        "action": "command",
        "value": "/占星",
        "style": "primary",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "ask",
        "label": "细解一下",
        "action": "input",
        "value": "帮我详细解读这次骰子",
        "style": "success",
        "row": 0,
    },
    {
        "__template_key": "button",
        "id": "symbol",
        "label": "查符号",
        "action": "input",
        "value": "/占星符号 ",
        "style": "default",
        "row": 1,
    },
]


@register("zhanxing", "雨爲/yuweitk", "占星骰子占卜插件（本地解读）", "1.2.0")
class ZhanxingDivinationPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None):
        super().__init__(context)
        # 框架在插件没有配置文件时只传 context，这里必须允许 config 为空。
        self.config = config if config is not None else {}
        # 兼容旧的查询接口
        self.symbol_meanings: dict[str, str] = {}
        for key, value in PLANETS_DEEP.items():
            self.symbol_meanings[key] = value["key"]
        for key, value in ZODIAC_DEEP.items():
            self.symbol_meanings[key] = value["key"]
        logger.info("[占星骰子] 插件已加载")

    # ---------- 解读 ----------

    def _interpret(self, planet: str, zodiac: str, house: str, question: str) -> str:
        """把三个骰面拼成一份完整解读。"""
        p = PLANETS_DEEP[planet]
        z = ZODIAC_DEEP[zodiac]
        h = HOUSES_DEEP[house]
        element = z.get("element", "")
        element_hint = ELEMENT_HINT.get(element, "")

        out: list[str] = []

        # 1. 骰面
        out.append(f"🪐 骰面：{planet} - {zodiac} - {HOUSE_LABEL.get(house, house)}")
        if question:
            out.append(f"所问：{question}")
        out.append("")

        # 2. 三维度拆解
        out.append("【行星 · 驱动力】")
        out.append(f"{planet}：{p['key']}")
        out.append(p["essence"])
        out.append(p["myth"])
        out.append("")

        out.append("【星座 · 表现方式】")
        out.append(
            f"{zodiac}：{z['key']}（{z['element']}象 · {z['mode']}）"
        )
        out.append(z["essence"])
        out.append(f"它让这件事{z['style']}。")
        if element_hint:
            out.append(f"{element_hint}。")
        out.append("")

        out.append("【宫位 · 作用领域】")
        out.append(f"{house}：{h['key']}")
        out.append(h["essence"])
        out.append(f"所以这件事{h['field']}，{h['focus']}。")
        out.append("")

        # 3. 组合解读
        out.append("【组合解读】")
        out.append(
            f"{planet}的驱动力，借由{zodiac}「{z['style']}」的方式显现，"
            f"最终落在{house}所指的{h['key'].split('、')[0]}领域。"
        )
        out.append(
            f"换句话说：你内心真正想要的是「{p['key'].split('、')[0]}」，"
            f"但它会以「{z['key'].split('、')[0]}」的方式显现，"
            f"并且集中体现在「{h['key'].split('、')[0]}」这件事上。"
        )
        out.append("")

        # 4. 正反两面
        out.append("【能量状态】")
        out.append(f"顺畅时：{p['up']}")
        out.append(f"受阻时：{p['down']}")
        out.append(f"需要留意：{z['shadow']}")
        out.append("")

        # 5. 分场景启示
        out.append("【分场景启示】")
        for scene in ("感情", "事业", "成长"):
            text = z.get("scenes", {}).get(scene) or h.get("scenes", {}).get(scene)
            if text:
                out.append(f"· {scene}：{text}")
        # 再补一条宫位专属
        house_scene = h.get("scenes", {}).get("感情", "")
        if house_scene:
            out.append(f"· 领域提醒：{house_scene}")
        out.append("")

        # 6. 行动建议
        out.append("【行动建议】")
        out.append(p["action"])
        out.append("")

        out.append("星辰只给方向，路还是要自己走。")
        return "\n".join(out)

    # ---------- 指令 ----------

    @filter.command("占星")
    async def cast_zhanxing(self, event: AstrMessageEvent, question: str = ""):
        """掷占星骰子。用法：/占星 [你的问题]"""
        event.stop_event()
        try:
            planet = random.choice(PLANETS)
            zodiac = random.choice(ZODIAC_SIGNS)
            house = random.choice(HOUSES)
            text = self._interpret(planet, zodiac, house, (question or "").strip())
            logger.info(f"[占星骰子] {planet}-{zodiac}-{house}")
            sent = await send_with_buttons(
                event,
                text,
                self.config.get("buttons"),
                callback_prefix="zx",
                fallback=DEFAULT_BUTTONS,
                log=logger.warning,
            )
            if not sent:
                yield event.plain_result(text)
        except Exception as exc:
            logger.error(f"[占星骰子] 解读失败：{exc}")
            yield event.plain_result(f"解读失败：{exc}")

    @filter.command("占星符号")
    async def explain_symbol(self, event: AstrMessageEvent, symbol: str = ""):
        """查询占星符号含义。用法：/占星符号 天蝎座"""
        event.stop_event()
        name = (symbol or "").strip()
        if not name:
            yield event.plain_result(
                "请指定符号，例如：/占星符号 天蝎座\n"
                f"可用行星：{'、'.join(PLANETS)}\n"
                f"可用星座：{'、'.join(ZODIAC_SIGNS)}\n"
                f"可用宫位：{'、'.join(HOUSES)}"
            )
            return

        if name in PLANETS_DEEP:
            d = PLANETS_DEEP[name]
            yield event.plain_result(
                f"✨ {name}（行星）\n"
                f"关键词：{d['key']}\n\n"
                f"{d['essence']}\n\n"
                f"{d['myth']}\n\n"
                f"顺畅时：{d['up']}\n"
                f"受阻时：{d['down']}\n"
                f"建议：{d['action']}"
            )
        elif name in ZODIAC_DEEP:
            d = ZODIAC_DEEP[name]
            yield event.plain_result(
                f"✨ {name}（星座 · {d['element']}象 · {d['mode']}）\n"
                f"关键词：{d['key']}\n\n"
                f"{d['essence']}\n\n"
                f"表现方式：{d['style']}\n"
                f"阴影面：{d['shadow']}"
            )
        elif name in HOUSES_DEEP:
            d = HOUSES_DEEP[name]
            yield event.plain_result(
                f"✨ {name}（宫位）\n"
                f"领域：{d['key']}\n\n"
                f"{d['essence']}\n\n"
                f"关注点：{d['focus']}"
            )
        else:
            yield event.plain_result(
                f"未找到符号：{name}\n"
                f"可用行星：{'、'.join(PLANETS)}\n"
                f"可用星座：{'、'.join(ZODIAC_SIGNS)}\n"
                f"可用宫位：{'、'.join(HOUSES)}"
            )

    @filter.button_action()
    async def on_button(self, event: AstrMessageEvent):
        """处理本插件按钮的 callback 动作。"""
        interaction = event.get_button_interaction()
        if interaction is None:
            return
        if not is_own_button(interaction.action_id, "zx"):
            return
        event.stop_event()
        data = interaction.data or {}
        value = str(data.get("c") or "").strip()
        if not value:
            return
        try:
            if value.startswith("/占星"):
                async for item in self.cast_zhanxing(event, ""):
                    yield item
            else:
                yield event.plain_result(f"未知动作：{value}")
        except Exception as exc:
            logger.error(f"[占星骰子] 按钮处理失败：{exc}")
            yield event.plain_result(f"执行失败：{exc}")

    async def terminate(self):
        logger.info("[占星骰子] 插件已卸载")
