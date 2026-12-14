"""Raiz do repositório: os caminhos padrão do framework partem dela, não do diretório atual."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
