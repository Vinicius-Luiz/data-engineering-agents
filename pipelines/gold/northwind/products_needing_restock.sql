SELECT
    p.product_id,
    p.product_name                                            AS produto,
    sp.company_name                                           AS fornecedor,
    p.units_in_stock                                          AS estoque_atual,
    p.units_on_order                                          AS em_pedido,
    p.reorder_level                                           AS ponto_de_reposicao,
    p.reorder_level - (p.units_in_stock + p.units_on_order)   AS deficit
FROM products p
LEFT JOIN suppliers sp ON sp.supplier_id = p.supplier_id
WHERE p.discontinued = 0
  AND p.units_in_stock + p.units_on_order < p.reorder_level
ORDER BY deficit DESC, p.product_id;
