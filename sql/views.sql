
-- Uma consulta por área de análise. Os dados são simulados.
CREATE VIEW vw_producao AS
SELECT data, CASE strftime('%m', data) WHEN '01' THEN 'Jan' WHEN '02' THEN 'Fev' WHEN '03' THEN 'Mar' WHEN '04' THEN 'Abr'
       WHEN '05' THEN 'Mai' WHEN '06' THEN 'Jun' WHEN '07' THEN 'Jul' WHEN '08' THEN 'Ago' WHEN '09' THEN 'Set'
       WHEN '10' THEN 'Out' WHEN '11' THEN 'Nov' ELSE 'Dez' END AS mes,
       CASE WHEN equipamento LIKE 'Envasadora%' THEN 'Gargalo' ELSE 'Demais' END AS destaque,
       CASE WHEN turno = '3º turno' THEN 'Gargalo' ELSE 'Demais' END AS destaque_turno, linha, equipamento, turno, categoria,
       horas_planejadas, horas_planejadas - horas_paradas AS horas_operando,
       (horas_planejadas - horas_paradas) * velocidade_ideal AS capacidade,
       produzido, produzido - refugo AS bom, refugo,
       ROUND(refugo * custo_unitario, 2) AS custo_refugo
FROM producao;

CREATE VIEW vw_paradas AS
SELECT data, linha, equipamento, turno, motivo, tipo, horas, 1 AS ocorrencias,
       CASE WHEN equipamento LIKE 'Envasadora%' THEN 'Gargalo' ELSE 'Demais' END AS destaque,
       ROUND(horas * 850, 2) AS custo_parada   -- premissa: R$ 850 por hora parada
FROM paradas;
