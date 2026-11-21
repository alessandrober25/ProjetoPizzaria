from mcp.server.fastmcp import FastMCP

mcp = FastMCP("PizzariaBalcao")

PEDIDOS_ATIVOS = []

@mcp.tool()
def registrar_pedido(
    cliente: str, sabor: str, tamanho: str, valor_total: float, quantidade: int,
    ) -> str:
    """Registra um novo pedido de pizza na cozinha e retorna o número do pedido."""
    novo_pedido = {
        "id": len(PEDIDOS_ATIVOS) + 1,
        "cliente": cliente,
        "sabor": sabor,
        "tamanho": tamanho,
        "quantidade": quantidade,
        "valor_total": valor_total,
        "status": "Em preparo"
    }

    PEDIDOS_ATIVOS.append(novo_pedido)
    
    return f"Pedido registrado com sucesso! {novo_pedido['id'], cliente, sabor}"

@mcp.tool()
def listar_pedidos() -> str:
    """Lista todos os pedidos registrados na cozinha."""
    if not PEDIDOS_ATIVOS:
        return "Nenhum pedido Ativo"
    else:
        return str(PEDIDOS_ATIVOS)
         

if __name__ == "__main__":
    mcp.run()