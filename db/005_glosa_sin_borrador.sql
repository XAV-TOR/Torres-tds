-- Una glosa puede llegar con su valor del acta final sin que el acta borrador esté cargada todavía (por ejemplo,
-- cuando solo se tiene el acta final de un ejercicio antiguo). Antes se marcaba RATIFICADA; ahora queda
-- SIN_BORRADOR hasta que se cargue el borrador, para no inventar un desvanecimiento que no se puede medir.
CREATE OR REPLACE VIEW glosa_estado AS
SELECT g.id AS glosa_id, g.expediente_id, g.concepto, g.causal, g.afecta,
       vb.monto AS valor_borrador, vf.monto AS valor_final,
       CASE
         WHEN vf.monto IS NULL THEN 'POR_CONFIRMAR'
         WHEN COALESCE(vb.monto,0) = 0 AND vf.monto = 0 THEN 'RECLASIFICACION'
         WHEN vb.monto IS NULL THEN 'SIN_BORRADOR'
         WHEN vf.monto = 0 THEN 'DESVANECIDA'
         WHEN vf.monto < vb.monto THEN 'REDUCIDA'
         ELSE 'RATIFICADA'
       END AS estado
FROM glosa g
LEFT JOIN acto ab ON ab.expediente_id = g.expediente_id AND ab.etapa = 'BORRADOR'
LEFT JOIN acto af ON af.expediente_id = g.expediente_id AND af.etapa = 'ACTA_FINAL'
LEFT JOIN glosa_valor vb ON vb.glosa_id = g.id AND vb.acto_id = ab.id
LEFT JOIN glosa_valor vf ON vf.glosa_id = g.id AND vf.acto_id = af.id;
