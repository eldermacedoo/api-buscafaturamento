SELECT
    tbn.Os->CodigoOs AS "CodigoOs",
    toc.Procedimento AS "ProcedimentoId",
    toc.Procedimento->Descricao AS "DescricaoProcedimento",
    toc.FontePagadora AS "FontePagadoraId",
    toc.FontePagadora->Descricao AS "DescricaoFontePagadora",
    tbn.Paciente->PessoaFisica AS "PessoaFisicaId",
    tbn.Paciente->PessoaFisica->CPF AS "CPF",
    tbn.Paciente->PessoaFisica->Nome AS "Nome",
    TO_CHAR(tbn.DataEnvio, 'YYYY-MM-DD') AS "DataEnvio",
    TO_CHAR(tbn.HoraEnvio, 'HH24:MI:SS') AS "HoraEnvio"
FROM dado.TblNotificacao tbn
LEFT JOIN dado.TblOsCobranca toc ON toc.Os = tbn.Os
WHERE
    CAST(
        CAST(tbn.DataEnvio AS VARCHAR(10))
        || ' ' ||
        CAST(tbn.HoraEnvio AS VARCHAR(8))
        AS TIMESTAMP
    ) >= DATEADD('minute', -30, GETDATE())
    AND CAST(
        CAST(tbn.DataEnvio AS VARCHAR(10))
        || ' ' ||
        CAST(tbn.HoraEnvio AS VARCHAR(8))
        AS TIMESTAMP
    ) <= GETDATE()
    AND toc.Procedimento IS NOT NULL
ORDER BY
    tbn.DataEnvio DESC,
    tbn.HoraEnvio DESC
