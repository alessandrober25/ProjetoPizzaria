import os
import psycopg
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP


load_dotenv()
mcp = FastMCP("PizzariaBalcao")
DATABASE_URL = os.getenv("DATABASE_URL")

@mcp.tool()
def registrar_pedido(
    cliente: str, sabor: str, tamanho: str, valor_total: float, quantidade: int,
    ) -> str:
    """Registra um novo pedido de pizza na cozinha e retorna o número do pedido."""
    
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO pedidos (cliente, sabor, tamanho, valor_total, quantidade) VALUES (%s, %s, %s , %s, %s) RETURNING id",
                    (cliente, sabor, tamanho, valor_total, quantidade)
                )
                novo_pedido = cursor.fetchone()[0]
                conn.commit()
        return f"Pedido #{novo_pedido} registrado com suceesso para o cliente {cliente}. ({quantidade}x {sabor} - {tamanho})."
    except Exception as e:
        return f"Erro ao registrar pedido. {e}"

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
    """Atualiza o status de um pedido específico na cozinha. Como exemplo: 'Em preparo', 'Pronto para entrega', 'Entregue'."""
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
    """Calcula o tempo dinâmico de preparo na cozinha e o prazo total de entrega com base na fila atual de pedidos ativos."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*)
                FROM pedidos
                WHERE status NOT IN ('Entregue', 'Cancelado', 'Pronto p/ Entrega')
            """)
            fila = cursor.fetchone()[0]

    preparo_minutos = 15 + max(0, fila - 1) * 3
    entrega_minutos = preparo_minutos + 15
    return {
        "pedidos_na_fila": fila,
        "preparo_cozinha_min": preparo_minutos,
        "prazo_total_entrega_min": entrega_minutos
    }

if __name__ == "__main__":
    mcp.run()