import os
import psycopg
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP


load_dotenv()
mcp = FastMCP("PizzariaBalcao")
DATABASE_URL = os.getenv("DATABASE_URL")

@mcp.tool()
def registrar_pedido(
    cliente: str,
    sabor: str,
    tamanho: str,
    valor_total: float,
    quantidade: int,
    observacoes: str = "",
) -> str:
    """Registra um novo pedido na cozinha. Exige o nome real do cliente (nunca use nomes genéricos)."""
    nomes_invalidos = {"", "cliente", "padrao", "padrão", "anonimo", "anônimo", "nao informado", "não informado"}
    if cliente.strip().lower() in nomes_invalidos:
        return "ERRO DE VALIDAÇÃO: Nome do cliente não informado. Pergunte o nome real do cliente e confirme entrega/retirada antes de registrar o pedido."

    try:
        with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO pedidos (cliente, sabor, tamanho, valor_total, quantidade, status, observacoes)
                    VALUES (%s, %s, %s, %s, %s, 'Recebido', %s)
                    RETURNING id
                    """,
                    (cliente.strip(), sabor, tamanho, valor_total, quantidade, observacoes)
                )
                novo_pedido = cursor.fetchone()[0]
                conn.commit()
        return f"Pedido #{novo_pedido} registrado com sucesso para {cliente}. ({quantidade}x {sabor} - {tamanho})."
    except Exception as e:
        print(f"[ERRO MCP registrar_pedido]: {e}", flush=True)
        return f"Erro ao registrar pedido: {e}"
    
@mcp.tool()
def listar_pedidos() -> str:
    """Lista todos os pedidos registrados na cozinha."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, cliente, sabor, tamanho, valor_total, quantidade, status FROM pedidos ORDER BY id DESC")
            linhas = cursor.fetchall()
    if not linhas:
        return "Nenhum pedido ativo no momento."
    pedidos = []
    for linha in linhas:
        pedidos.append(f"ID: {linha[0]}, Cliente: {linha[1]}, Sabor: {linha[2]}, Tamanho: {linha[3]}, Valor Total: {linha[4]}, Quantidade: {linha[5]}, Status: {linha[6]}")
    return "\n".join(pedidos)
    
@mcp.tool()
def atualizar_status_pedido(pedido_id: int, novo_status: str) -> str:
    """Atualiza o status de um pedido específico na cozinha. Como exemplo: 'Em preparo', 'Pronto p/ Entrega', 'Entregue'."""
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE pedidos SET status = %s WHERE id = %s",
                    (novo_status, pedido_id)
                )
                if cursor.rowcount == 0:
                    return f"Pedido #{pedido_id} não encontrado."
                conn.commit()
        return f"Status do pedido #{pedido_id} atualizado para '{novo_status}'."
    except Exception as e:
        return f"Erro ao atualizar status do pedido. {e}"

@mcp.tool()
def cancelar_pedido(pedido_id: int) -> str:
    """Cancela um pedido específico na cozinha."""
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM pedidos WHERE id = %s",
                    (pedido_id,)
                )
                if cursor.rowcount == 0:
                    return f"Pedido #{pedido_id} não encontrado."
                conn.commit()
        return f"Pedido #{pedido_id} cancelado com sucesso."
    except Exception as e:
        return f"Erro ao cancelar pedido. {e}"

@mcp.tool()
def consultar_prazo_estimado() -> dict:
    """Calcula o tempo total estimado em minutos."""
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT COALESCE(SUM(quantidade), 0)
                FROM pedidos
                WHERE COALESCE(status, 'Recebido') NOT IN ('Entregue', 'Cancelado', 'Pronto p/ Entrega')
            """)
            pizzas_ativas = cursor.fetchone()[0]

    tempo_estimado = 30 + max(0, int(pizzas_ativas) - 1) * 3
    return {
        "tempo_estimado_min": tempo_estimado
    }

if __name__ == "__main__":
    mcp.run()