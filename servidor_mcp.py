import os
import psycopg
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()
mcp = FastMCP("PizzariaBalcao")
DATABASE_URL = os.getenv("DATABASE_URL")

PEDIDOS_ATIVOS = []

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
            cursor.execute("SELECT id, cliente, sabor, tamanho, valor_total, quantidade FROM pedidos ORDER BY id DESC")
            linhas = cursor.fetchall()
    if not linhas:
        return "Nenhum pedido ativo no momento."
    pedidos = []
    for linha in linhas:
        pedidos.append(f"ID: {linha[0]}, Cliente: {linha[1]}, Sabor: {linha[2]}, Tamanho: {linha[3]}, Valor Total: {linha[5]}, Quantidade: {linha[4]}")
    return "\n".join(pedidos)
    
         

if __name__ == "__main__":
    mcp.run()