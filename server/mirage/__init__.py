# -*- coding: utf-8 -*-
"""mirage — 对标被测服务端（NestJS，25 模块 / 146 端点）的可运行重建服务"""
from .app import create_app  # noqa: F401

__all__ = ["create_app"]
