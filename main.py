"""占星骰子：本地解读版。

掷出「行星-星座-宫位」三骰，解读完全由本地知识库生成，不调用 AI。
每个维度独立成篇，再合起来给组合解读与行动建议。
"""

from __future__ import annotations

import random

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

from .buttons import (
    is_own_button,
    resolve_wake_prefix,
    send_with_buttons,
)
from .dice_reading import interpret
from .zhanxing_deep import (
    HOUSES_DEEP,
    PLANETS_DEEP,
    ZODIAC_DEEP,
)

PLANETS = list(PLANETS_DEEP.keys())
ZODIAC_SIGNS = list(ZODIAC_DEEP.keys())
HOUSES = list(HOUSES_DEEP.keys())

# 默认按钮：再掷一次、查符号、或让机器人细解
DEFAULT_BUTTONS = [
    {
        "__template_key": "button",
        "id": "again",
        "label": "再掷一次",
        "action": "command",
        "value": "占星",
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
        "value": "占星符号 ",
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
        return interpret(planet, zodiac, house, question)

    # ---------- 指令 ----------

    @filter.command("占星")
    async def cast_zhanxing(self, event: AstrMessageEvent, question: str = ""):
        """掷占星骰子。用法：/占星 [你的问题]"""
        event.stop_event()
        try:
            raw = (getattr(event, "message_str", "") or "").strip().split(maxsplit=1)
            if len(raw) == 2 and raw[1].startswith(question or ""):
                question = raw[1]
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
                wake_prefix=resolve_wake_prefix(self.context, event),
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
