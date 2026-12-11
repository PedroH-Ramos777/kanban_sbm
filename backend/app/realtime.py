"""
================================================================================
realtime.py — Gerenciador de Conexões em Tempo Real (Server-Sent Events / SSE)
================================================================================
Responsabilidade:
    Manter a lista de TVs/painéis conectados via SSE (`/api/painel/stream`) e
    disparar notificações instantâneas sempre que uma OP for criada, alterada,
    excluída, tiver etapa atualizada ou receber/perder um anexo PDF.

Onde ajustar comportamento:
    - `INTERVALO_HEARTBEAT_SEGUNDOS`: frequência do sinal de "estou vivo" enviado
      para evitar que proxies/Nginx fechem a conexão por ociosidade.
================================================================================
"""

import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from app.config import settings

# Envia um comentário SSE a cada 20 segundos quando não há mudanças na fábrica
INTERVALO_HEARTBEAT_SEGUNDOS = 20

# Limite de eventos pendentes por cliente para evitar consumo infinito de memória
TAMANHO_MAXIMO_FILA_CLIENTE = 50


def formatar_sse(evento: str, dados: dict[str, Any]) -> str:
    """
    Formata uma mensagem seguindo o padrão oficial Server-Sent Events (SSE):
        event: <nome_do_evento>
        data: <json>

        (linha em branco obrigatória para finalizar o evento)
    """
    payload = json.dumps(dados, ensure_ascii=False, default=str)
    return f"event: {evento}\ndata: {payload}\n\n"


class GerenciadorSSE:
    """Barramento leve em memória para broadcast de atualizações para as TVs."""

    def __init__(self) -> None:
        self._assinantes: set[asyncio.Queue[str]] = set()

    @asynccontextmanager
    async def conectar(self):
        """
        Registra uma nova TV conectada ao stream e garante a remoção da fila
        quando a aba/TV fechar a conexão.
        """
        fila: asyncio.Queue[str] = asyncio.Queue(maxsize=TAMANHO_MAXIMO_FILA_CLIENTE)
        self._assinantes.add(fila)
        try:
            yield fila
        finally:
            self._assinantes.discard(fila)

    def publicar(self, evento: str, dados: dict[str, Any] | None = None) -> None:
        """
        Envia o evento para todos os painéis conectados sem bloquear a requisição
        de quem salvou a alteração na tela `/operacao`.
        """
        if not self._assinantes:
            return

        corpo = dict(dados or {})
        corpo.setdefault("timestamp", datetime.now(settings.timezone).isoformat())
        mensagem = formatar_sse(evento, corpo)

        for fila in list(self._assinantes):
            # Se a fila de algum cliente travado encher, descarta o evento mais antigo
            if fila.full():
                try:
                    fila.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                fila.put_nowait(mensagem)
            except asyncio.QueueFull:
                pass


# Instância global compartilhada entre os routers e o stream SSE
gerenciador_sse = GerenciadorSSE()
