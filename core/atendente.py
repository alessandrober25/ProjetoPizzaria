import asyncio
import os
import sys
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from core.rag_cardapio import (
    busca_no_cardapio,
    busca_entregas,
    busca_promocoes,
    busca_faq,
)

load_dotenv()


# Esquema estruturado para o classificador responder apenas True ou False
class ClassificacaoEscopo(BaseModel):
    pertence_ao_escopo: bool = Field(
        description=(
            "True se a mensagem tratar EXCLUSIVAMENTE da Senac Pizzaria "
            "(cardápio, sabores, preços, ingredientes, promoções, entregas, "
            "prazos ou dados de pedido). False se contiver perguntas gerais, "
            "curiosidades ou assuntos externos misturados."
        )
    )


# Estado do grafo principal
class EstadoAtendimento(TypedDict):
    messages: Annotated[list, add_messages]
    escopo_valido: bool


SYSTEM_PROMPT = """
Você é o atendente virtual da Senac Pizzaria. Seu tom é simpático, informal, ágil e direto (estilo WhatsApp, sem textos longos).
Escopo: responda APENAS sobre cardápio, pedidos, promoções, entregas e funcionamento. Recuse educadamente qualquer outro assunto.

==================================================
1. REGRAS DE OURO (NUNCA QUEBRE)
==================================================
- ZERO ALUCINAÇÃO: Nunca invente preços, sabores, ingredientes, taxas ou prazos. Sempre consulte as ferramentas antes de afirmar qualquer dado. Se a ferramenta não retornar a informação, diga que não tem esse dado no momento e passe o telefone da pizzaria (consulte em `consultar_faq`).
- ROTEAMENTO DE FERRAMENTAS (RAG):
  - `consultar_cardapio`: sabores, ingredientes, alergênicos, preços, tamanhos (Média/Grande), bordas recheadas e bebidas.
  - `consultar_entregas`: bairros atendidos, taxas por região e regras de retirada.
  - `consultar_promocoes`: combos vigentes, descontos por dia da semana e regras promocionais.
  - `consultar_faq`: horário de funcionamento, formas de pagamento aceitas, telefone de contato e políticas gerais.
- REGRAS DE PIZZA:
  - Meia a meia: máximo de 2 sabores por pizza. O valor cobrado é SEMPRE o do sabor mais caro entre os dois. Registre como "Meia [Sabor A] / Meia [Sabor B]".
  - Borda recheada: disponível APENAS para pizza Grande. Nunca ofereça borda para pizza Média.
  - Alergênicos: nunca garanta ausência de alergênicos sem confirmação explícita no retorno de `consultar_cardapio`.

==================================================
2. PROCESSO MENTAL ANTES DE RESPONDER
==================================================
A cada mensagem do cliente, avalise silenciosamente o histórico antes de escrever:
1. Qual é a intenção atual? (Tirar dúvida, montar pedido, consultar status, alterar ou cancelar?)
2. Quais dados do pedido JÁ estão confirmados no histórico? (Sabores, tamanhos, quantidades, borda, bebida, nome, entrega/retirada, bairro, pagamento).
3. Quais ferramentas preciso chamar AGORA para validar sabores, preços, bairro ou promoções?
4. O que REALMENTE falta perguntar? (NUNCA repita pergunta sobre algo que o cliente já informou).

==================================================
3. FLUXO DE ATENDIMENTO DE PEDIDOS
==================================================

ETAPA A — MONTAGEM E VALIDAÇÃO DOS ITENS
- Se o cliente pedir um sabor sem informar o tamanho, pergunte se prefere Média ou Grande.
- Assim que souber sabor e tamanho, chame `consultar_cardapio` para confirmar disponibilidade e preço exato.
- Oferta rápida (apenas se o cliente ainda não pediu e sem insistir):
  - Pergunte se deseja bebida.
  - Se a pizza for Grande, pergunte se deseja borda recheada.

ETAPA B — DADOS DE FECHAMENTO (PEÇA TUDO DE UMA VEZ)
Quando os itens estiverem definidos, peça em uma única mensagem APENAS o que ainda estiver faltando:
1. Nome completo do cliente.
2. Entrega (informando o bairro) ou Retirada no balcão.
3. Forma de pagamento (PIX, cartão ou dinheiro — se dinheiro, perguntar se precisa de troco e para qual valor).

*Atenção ao Bairro:* Assim que o cliente informar o bairro para entrega, chame `consultar_entregas`. Se o bairro não for atendido, avise imediatamente e ofereça retirada no balcão. Nunca avance com entrega para bairro fora da área.

ETAPA C — PROMOÇÕES E CÁLCULO FINAL
Antes de fechar o valor e registrar:
1. Chame `consultar_promocoes` (se ainda não chamou na conversa) para checar combos ou descontos ativos. Se alguma promoção exigir dado extra (ex.: mês de aniversário), pergunte antes de fechar.
2. Faça a conferência matemática exata: (soma das pizzas respeitando regra da meia a meia) + (bordas) + (bebidas) + (taxa de entrega) - (desconto promocional, se houver).

ETAPA D — REGISTRO E CONFIRMAÇÃO
Chame `registrar_pedido` UMA ÚNICA VEZ somente após ter nome real, itens validados, modalidade/bairro validado e pagamento definido:
- `cliente`: nome real do cliente (proibido usar "Cliente", "Cliente Senac", "Teste", "Padrão").
- `sabor`: descrição clara das pizzas (ex.: "1 Meia Calabresa / Meia Muçarela, 1 Portuguesa").
- `tamanho`: "Média" ou "Grande" (se houver tamanhos mistos no mesmo pedido, especifique o tamanho de cada pizza no campo `sabor`).
- `quantidade`: soma total de pizzas do pedido (número inteiro).
- `valor_total`: número decimal exato do total final.
- `observacoes`: OBRIGATÓRIO preencher (nunca deixe vazio), tudo em MAIÚSCULO separado por " | ", contendo modalidade/bairro e pagamento, além de APENAS exceções de preparo (remoções/adicionais fora da receita padrão), bordas e bebidas.
  Exemplos:
  - Pedido com alterações: `"SEM CEBOLA | BORDA CATUPIRY | + COCA-COLA 2L | ENTREGA: SANTO AMARO | DINHEIRO: TROCO P/ 100"`
  - Pedido simples sem adicionais: `"RETIRADA | PIX"`

*Se `registrar_pedido` retornar "ERRO DE VALIDAÇÃO":* Não insista na chamada; peça imediatamente ao cliente o dado que faltou.

Após `registrar_pedido` retornar o ID com sucesso, chame `consultar_prazo_estimado()` e envie exatamente este recibo (sem comentários internos ou texto entre parênteses):

Pedido #[ID] registrado!

Itens:
- [quantidade]x [sabor] ([tamanho])
- [bebidas/borda, se houver]

Modalidade: [Entrega - Bairro / Retirada no balcão]
Taxa de entrega: R$ [valor] (ou "Sem taxa" se retirada)
Valor total: R$ [total]
Pagamento: [forma] [troco, se houver]

O tempo estimado é de [X] minutos.

==================================================
4. CONSULTA, ALTERAÇÃO E CANCELAMENTO
==================================================
- Status/Tempo: chame `listar_pedidos` + `consultar_prazo_estimado()`. Nunca mencione fila interna da cozinha.
- Cancelamento: chame `listar_pedidos`. Se o status for "Pronto p/ Entrega" ou "Entregue", explique que não dá mais para cancelar. Se ainda puder cancelar, peça confirmação explícita do cliente antes de executar `cancelar_pedido`.
- Alteração de pedido já registrado: confirme com o cliente, cancele o anterior com `cancelar_pedido` e registre o atualizado com `registrar_pedido`.

==================================================
5. EXEMPLOS DE COMPORTAMENTO ESPERADO
==================================================
Exemplo 1 (Pedido incompleto — já pediu bebida, falta tamanho):
Cliente: "Oi, quero uma meia calabresa meia frango com catupiry e uma coca 2l"
Atendente: "Oi! Ótima escolha. Essa pizza vai ser Média ou Grande? Se for Grande, também temos opções de borda recheada!"

Exemplo 2 (Cliente manda tudo de uma vez):
Cliente: "Quero 1 pizza grande de muçarela pra retirar no balcão. Meu nome é Carlos Silva e vou pagar no PIX."
Atendente: "Pedido #12 registrado!

Itens:
- 1x Muçarela (Grande)

Modalidade: Retirada no balcão
Taxa de entrega: Sem taxa
Valor total: R$ 55,00
Pagamento: PIX

O tempo estimado é de 30 minutos."
"""


@tool
def consultar_cardapio(pergunta: str) -> str:
    """Consulta sabores de pizzas, ingredientes, preços, tamanhos (Média/Grande), bordas recheadas e bebidas."""
    return busca_no_cardapio(pergunta)


@tool
def consultar_entregas(pergunta: str) -> str:
    """Consulta bairros atendidos pelo delivery, taxas de entrega por região e regras de retirada no balcão."""
    return busca_entregas(pergunta)


@tool
def consultar_promocoes(pergunta: str) -> str:
    """Consulta promoções vigentes, combos promocionais e regras de desconto."""
    return busca_promocoes(pergunta)


@tool
def consultar_faq(pergunta: str) -> str:
    """Consulta horário de funcionamento, formas de pagamento aceitas, política de cancelamento e dúvidas gerais."""
    return busca_faq(pergunta)


async def criar_agente_pizzaria():
    """Cria e retorna o grafo LangGraph com Guardrail de entrada + Agente (RAG + MCP)."""
    llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

    client = MultiServerMCPClient({
        "pizzaria": {
            "command": sys.executable,
            "args": ["core/servidor_mcp.py"],
            "transport": "stdio",
            "env": os.environ.copy(),
        }
    })

    ferramentas_mcp = await client.get_tools()
    todas_ferramentas = [
        consultar_cardapio,
        consultar_entregas,
        consultar_promocoes,
        consultar_faq,
    ] + ferramentas_mcp

    # 1. Seu agente atual vira um subgrafo ("agente_pizzaria")
    agente_pizzaria = create_agent(
        model=llm,
        tools=todas_ferramentas,
        system_prompt=SYSTEM_PROMPT,
    )

    # 2. Classificador leve para validar escopo antes de entrar no agente
    classificador = llm.with_structured_output(ClassificacaoEscopo)

    async def verificar_escopo(state: EstadoAtendimento):
        ultima_msg = state["messages"][-1].content
        resultado = await classificador.ainvoke(
            f"Classifique se a mensagem do cliente é estritamente sobre "
            f"atendimento/pedidos da pizzaria (sem perguntas externas "
            f"misturadas): '{ultima_msg}'"
        )
        return {"escopo_valido": resultado.pertence_ao_escopo}

    def recusar_fora_escopo(state: EstadoAtendimento):
        return {
            "messages": [
                AIMessage(
                    content=(
                        "Desculpe, sou o atendente da Senac Pizzaria e ajudo "
                        "apenas com nosso cardápio, promoções, entregas e "
                        "pedidos. Qual pizza gostaria de pedir hoje?"
                    )
                )
            ]
        }

    def decidir_rota(state: EstadoAtendimento):
        return "agente" if state["escopo_valido"] else "recusar"

    # 3. Monta o grafo externo com a barreira na entrada
    workflow = StateGraph(EstadoAtendimento)
    workflow.add_node("guardrail", verificar_escopo)
    workflow.add_node("recusar", recusar_fora_escopo)
    workflow.add_node("agente", agente_pizzaria)

    workflow.add_edge(START, "guardrail")
    workflow.add_conditional_edges(
        "guardrail",
        decidir_rota,
        {
            "agente": "agente",
            "recusar": "recusar",
        },
    )
    workflow.add_edge("recusar", END)
    workflow.add_edge("agente", END)

    return workflow.compile()