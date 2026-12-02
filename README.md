# Acidentes nas rodovias federais em 2025: um dashboard em Grafana

Trabalho 2 da disciplina Processamento e Visualização de Dados (PVD), do curso de Ciência da Computação da UFSCar. A proposta era escolher uma ferramenta de visualização, aprender a usar e montar um dashboard com uma base de dados real. Nosso grupo ficou com o Grafana e usou a base de acidentes da Polícia Rodoviária Federal (PRF) de 2025.

Grupo: Rafael Yugo Hashimoto, Rafaela Silva Ruis e Vitor Rodrigues da Mata.

## O que o dashboard responde

A medida de gravidade usada em quase todos os painéis é a letalidade, o número de mortos a cada 100 acidentes.

- P1, quando? Em que semanas, dias e horários os acidentes se concentram e quando eles são mais graves. À noite a letalidade é 11,5, contra 6,2 de dia.
- P2, por quê? Quais causas e tipos de acidente matam mais. Colisão frontal e atropelamento são só 10,7% dos acidentes, mas somam 46% das mortes.
- P3, onde? Quais estados e trechos de rodovia concentram os acidentes graves. Norte e Nordeste têm o dobro da letalidade do Sul e do Sudeste.

São 13 visualizações de 7 tipos (Stat, Time series, Bar chart, Table, Bar gauge, Pie chart e Geomap) e três filtros que valem para todos os painéis: UF, classificação do acidente e condição meteorológica, além do seletor de período do próprio Grafana.

Se você só quer olhar, existe uma versão estática publicada (os filtros aparecem, mas não recalculam nada):
https://snapshots.raintank.io/dashboard/snapshot/CA5zNhr274FdCD8gleG4rPef5mmlUXCY

Os prints estão na pasta [`prints/`](prints/).

![Visão geral do dashboard](prints/01_visao_geral.png)

## Como rodar na sua máquina

Você só precisa do [Docker](https://docs.docker.com/get-docker/) com o Docker Compose (no Windows e no macOS ele já vem com o Docker Desktop). Não precisa instalar Grafana, PostgreSQL nem Python.

1. Clone o repositório e entre na pasta:

   ```bash
   git clone https://github.com/RafaMortandela/pvd-trabalho2-grafana.git
   cd pvd-trabalho2-grafana
   ```

2. Suba os containers:

   ```bash
   docker compose up -d
   ```

   Na primeira vez o Docker baixa as imagens do Grafana e do PostgreSQL, e o banco carrega os 72.529 acidentes de `db/acidentes.csv`. Isso leva uns dois minutos, dependendo da internet.

3. Abra http://localhost:3000 no navegador. O dashboard "Acidentes nas rodovias federais · PRF 2025" já abre como página inicial, sem login. Para editar painéis, entre com usuário `admin` e senha `admin` (o Grafana pede para trocar a senha, mas dá para pular).

Para desligar:

```bash
docker compose down
```

Para apagar também o banco e começar do zero (útil se você mudar o CSV):

```bash
docker compose down -v
```

### Se algo não funcionar

- Porta ocupada: o Grafana usa a porta 3000 e o PostgreSQL a 5433. Se alguma já estiver em uso, troque o número da esquerda em `ports` no `docker-compose.yml` (por exemplo `"3001:3000"`) e acesse a porta nova.
- Painéis vazios ("No data"): confira se o período no canto superior direito está dentro de 2025. Os dados vão de 1º/jan a 31/dez de 2025.
- Banco vazio depois de mexer nos arquivos: o PostgreSQL só roda o script de carga na primeira inicialização. Rode `docker compose down -v` e suba de novo.

## Como os dados foram preparados

O arquivo original (`dados_brutos/datatran2025.zip`) vem do portal de [dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), na versão "agrupados por ocorrência". O script `preprocessamento.py` faz a limpeza:

- lê o CSV em Latin-1 com separador `;` e converte os textos para UTF-8;
- troca a vírgula decimal por ponto em km, latitude e longitude;
- junta data e horário num timestamp (`data_hora`), que é a coluna de tempo usada pelo Grafana;
- confere as coordenadas contra os limites do Brasil e preenche categorias vazias com "Não informado";
- cria colunas derivadas: região, hora, dia da semana, fim de semana, acidente fatal, rodovia e trecho de 10 km.

O resultado é o `db/acidentes.csv`, que já está no repositório. Para gerar de novo:

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
unzip dados_brutos/datatran2025.zip -d dados_brutos
python preprocessamento.py dados_brutos/datatran2025.csv db/acidentes.csv
docker compose down -v && docker compose up -d
```

## Estrutura do repositório

| Caminho | O que é |
|---|---|
| `docker-compose.yml` | Sobe o PostgreSQL 16 e o Grafana OSS 11.5.2 |
| `db/01_schema_carga.sql` | Cria a tabela, carrega o CSV, cria índices e um usuário só de leitura para o Grafana |
| `db/acidentes.csv` | Dados já tratados |
| `grafana/provisioning/` | Configuração automática da fonte de dados e do dashboard |
| `grafana/dashboards/acidentes_prf_2025.json` | O dashboard em si |
| `gerar_dashboard.py` | Gera o JSON do dashboard (painéis, consultas SQL e filtros) |
| `criar_snapshot.py` | Publica um snapshot do dashboard com os dados embutidos |
| `preprocessamento.py` | Limpeza e colunas derivadas |
| `prints/` | Capturas de tela usadas no relatório |

O dashboard foi escrito como código: em vez de montar painel por painel na interface, o `gerar_dashboard.py` monta o JSON e o Grafana carrega esse arquivo ao iniciar. Se você mudar o script, rode `python gerar_dashboard.py` e reinicie o Grafana com `docker compose restart grafana`.
