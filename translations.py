"""Bilingual (ES/EN) source-of-truth dicts for the mobile frontend's i18n.

Categories are stored in English (single source of truth — see
scripts/seed_categories.py) and get a Spanish display name from CATEGORY_ES
below. Account names, and categories the owner added that CATEGORY_ES doesn't
know, are the owner's own data: their translations live in the database
(accounts.name_en, categories.name_es — set with scripts/seed_rules.py), so
this file carries nothing owner-specific.

Pure data now — no functions. Until Phase 5 (2026-08-06) this module also
held the Streamlit app's t()/get_lang()/set_lang() (session-state-backed,
persisted to a gitignored data/.lang file); those died with app.py and
app_pages/, since frontend/src/lib/i18n/useT.ts + LangContext.tsx
(localStorage-backed) are the only remaining consumer of language state.
The two scripts that still import this module
(scripts/seed_categories.py, scripts/export_translations_json.py) only ever
touched the raw dicts, never those functions — recover the Streamlit-era
versions from git history if some other Python consumer ever needs them
again.
"""

UI_STRINGS: dict[str, dict[str, str]] = {
    # Shared / generic — reused across pages
    "label_cuenta": {"es": "Cuenta", "en": "Account"},
    "label_categoria": {"es": "Categoría", "en": "Category"},
    "label_moneda": {"es": "Moneda", "en": "Currency"},
    "label_fecha": {"es": "Fecha", "en": "Date"},
    "label_hora": {"es": "Hora", "en": "Time"},
    "label_nota_opcional": {"es": "Nota (opcional)", "en": "Note (optional)"},
    "label_tipo": {"es": "Tipo", "en": "Type"},
    "label_monto": {"es": "Monto", "en": "Amount"},
    "opt_todas": {"es": "Todas", "en": "All"},
    "opt_todos": {"es": "Todos", "en": "All"},
    "label_n_seleccionadas": {"es": "{n} seleccionadas", "en": "{n} selected"},
    "btn_guardar": {"es": "Guardar", "en": "Save"},
    "btn_eliminar": {"es": "Eliminar", "en": "Delete"},
    "btn_cargar_mas": {"es": "Cargar más", "en": "Load more"},
    "err_monto_mayor_cero": {"es": "El monto debe ser mayor a 0.", "en": "The amount must be greater than 0."},
    "err_fecha_vacia": {"es": "Debes indicar una fecha.", "en": "You need to specify a date."},

    # Account types (db.queries.ACCOUNT_TYPE_LABELS)
    "account_type_cash": {"es": "💵 Efectivo y ahorros", "en": "💵 Cash & savings"},
    "account_type_credit_card": {"es": "💳 Tarjetas de crédito", "en": "💳 Credit cards"},
    "account_type_investment": {"es": "📈 Inversión", "en": "📈 Investments"},

    # Language toggle (ui.py)
    "label_idioma": {"es": "Idioma", "en": "Language"},

    # Sidebar navigation labels (st.Page titles — separate from the on-page
    # st.title() heading, which keeps its emoji inline via title_* above)
    "btn_cerrar": {"es": "Cerrar", "en": "Close"},
    "tab_presupuesto_personal": {"es": "Personal", "en": "Personal"},
    "tab_presupuesto_hogar": {"es": "Hogar", "en": "Household"},
    "tab_presupuesto_configurar": {"es": "Configurar", "en": "Set up"},
    "caption_quedan_de": {"es": "de {total} · gastado {spent}", "en": "of {total} · spent {spent}"},
    "caption_sin_presupuesto_gasto": {"es": "Gasto sin presupuesto ({n})", "en": "Spending without a budget ({n})"},
    "metric_neto": {"es": "Neto", "en": "Net"},
    "label_queda_mes": {"es": "Queda este mes", "en": "Left this month"},
    "btn_filtros": {"es": "Filtros", "en": "Filters"},
    "btn_limpiar_filtros": {"es": "Limpiar", "en": "Clear"},
    "label_hoy": {"es": "Hoy", "en": "Today"},
    "label_ayer": {"es": "Ayer", "en": "Yesterday"},
    "label_n_meses": {"es": "{n} meses", "en": "{n} months"},
    "nav_movimientos": {"es": "Movimientos", "en": "Activity"},
    "nav_hogar": {"es": "Hogar", "en": "Household"},
    "nav_mas": {"es": "Más", "en": "More"},
    "label_navegacion": {"es": "Navegación principal", "en": "Main navigation"},
    "nav_resumen": {"es": "Resumen", "en": "Summary"},
    "nav_cuentas": {"es": "Cuentas", "en": "Accounts"},
    "nav_transacciones": {"es": "Transacciones", "en": "Transactions"},
    "nav_presupuestos": {"es": "Presupuestos", "en": "Budgets"},
    "nav_deudas": {"es": "Deudas", "en": "Debts"},
    "nav_inversiones": {"es": "Inversiones", "en": "Investments"},
    "nav_gastos_hogar": {"es": "Gastos Hogar", "en": "Household"},
    "nav_reportes": {"es": "Reportes", "en": "Reports"},

    # app.py — Resumen
    "page_title_resumen": {"es": "Mi Presupuesto", "en": "My Budget"},
    "title_resumen": {"es": "💰 Resumen", "en": "💰 Summary"},
    "err_no_db": {
        "es": "Falta `DATABASE_URL` en tu archivo `.env` — es la cadena de conexión a Supabase. Míralo en `.env.example`.",
        "en": "`DATABASE_URL` is missing from your `.env` file — it's the Supabase connection string. See `.env.example`.",
    },
    "info_sin_cuentas": {"es": "Todavía no hay cuentas. Ve a la página Cuentas para crear una.", "en": "No accounts yet. Go to the Accounts page to create one."},
    "subheader_patrimonio_total": {"es": "Patrimonio total", "en": "Total net worth"},
    "subheader_saldos": {"es": "Saldos por cuenta", "en": "Balances by account"},
    "subheader_este_mes": {"es": "Este mes", "en": "This month"},
    "caption_sin_movimientos_mes": {"es": "Sin movimientos registrados este mes todavía.", "en": "No transactions recorded this month yet."},
    "metric_ingresos": {"es": "Ingresos", "en": "Income"},
    "metric_gastos": {"es": "Gastos", "en": "Expenses"},
    "subheader_ultimas_tx": {"es": "Últimas transacciones", "en": "Latest transactions"},
    "col_categoria": {"es": "categoría", "en": "category"},
    "col_subcategoria": {"es": "subcategoría", "en": "subcategory"},
    "col_id": {"es": "id", "en": "id"},
    "col_date": {"es": "fecha", "en": "date"},
    "col_account": {"es": "cuenta", "en": "account"},
    "col_currency": {"es": "moneda", "en": "currency"},
    "col_type": {"es": "tipo", "en": "type"},
    "col_amount": {"es": "monto", "en": "amount"},
    "col_note": {"es": "nota", "en": "note"},
    "col_payee": {"es": "beneficiario", "en": "payee"},
    "col_labels": {"es": "etiquetas", "en": "labels"},
    "col_source": {"es": "origen", "en": "source"},
    "col_needs_review": {"es": "revisar", "en": "needs review"},
    "col_payment_type": {"es": "medio de pago", "en": "payment method"},
    "col_total": {"es": "total", "en": "total"},
    "col_from_account": {"es": "cuenta origen", "en": "from account"},
    "col_to_account": {"es": "cuenta destino", "en": "to account"},
    "col_from_amount": {"es": "monto sale", "en": "amount out"},
    "col_to_amount": {"es": "monto entra", "en": "amount in"},
    "col_from_currency": {"es": "moneda origen", "en": "from currency"},
    "col_to_currency": {"es": "moneda destino", "en": "to currency"},
    "val_expense": {"es": "gasto", "en": "expense"},
    "val_income": {"es": "ingreso", "en": "income"},

    # app_pages/cuentas.py
    "page_title_cuentas": {"es": "Cuentas", "en": "Accounts"},
    "title_cuentas": {"es": "🏦 Cuentas", "en": "🏦 Accounts"},
    "tab_activas": {"es": "Activas", "en": "Active"},
    "tab_archivadas": {"es": "Archivadas", "en": "Archived"},
    "tab_nueva_cuenta": {"es": "Nueva cuenta", "en": "New account"},
    "info_sin_cuentas_activas": {"es": "No hay cuentas activas.", "en": "No active accounts."},
    "btn_archivar": {"es": "Archivar", "en": "Archive"},
    "caption_sin_archivadas": {"es": "No hay cuentas archivadas.", "en": "No archived accounts."},
    "btn_reactivar": {"es": "Reactivar", "en": "Reactivate"},
    "label_nombre_cuenta": {"es": "Nombre de la cuenta", "en": "Account name"},
    "label_tipo_cuenta": {"es": "Tipo de cuenta", "en": "Account type"},
    "btn_crear_cuenta": {"es": "Crear cuenta", "en": "Create account"},
    "err_nombre_vacio": {"es": "El nombre no puede estar vacío.", "en": "The name can't be empty."},
    "success_cuenta_creada": {"es": "Cuenta '{name}' creada.", "en": "Account '{name}' created."},

    # app_pages/transacciones.py
    "page_title_transacciones": {"es": "Transacciones", "en": "Transactions"},
    "title_transacciones": {"es": "🧾 Transacciones", "en": "🧾 Transactions"},
    "tab_movimientos": {"es": "Movimientos", "en": "Ledger"},
    "tab_agregar_tx": {"es": "Agregar transacción", "en": "Add transaction"},
    "tab_agregar_transferencia": {"es": "Agregar transferencia", "en": "Add transfer"},
    "tab_transferencias": {"es": "Transferencias", "en": "Transfers"},
    "checkbox_solo_revision": {"es": "Solo marcadas para revisión", "en": "Only flagged for review"},
    "checkbox_solo_compartido": {"es": "Solo compartidas con pareja", "en": "Only shared with partner"},
    "label_fecha_desde": {"es": "Desde", "en": "From"},
    "label_fecha_hasta": {"es": "Hasta", "en": "To"},
    "caption_n_movimientos": {"es": "{n} movimientos", "en": "{n} transactions"},
    "opt_nueva_categoria": {"es": "+ Nueva categoría", "en": "+ New category"},
    "label_nombre_nueva_categoria": {"es": "Nombre de la nueva categoría", "en": "New category name"},
    "opt_gasto": {"es": "Gasto", "en": "Expense"},
    "opt_ingreso": {"es": "Ingreso", "en": "Income"},
    "label_medio_pago": {"es": "Medio de pago", "en": "Payment method"},
    "pay_cash": {"es": "Efectivo", "en": "Cash"},
    "pay_credit_card": {"es": "Tarjeta de crédito", "en": "Credit card"},
    "pay_transfer": {"es": "Transferencia", "en": "Transfer"},
    "label_nota_opcional_full": {"es": "Nota (opcional)", "en": "Note (optional)"},
    "label_beneficiario": {"es": "Beneficiario/comercio (opcional)", "en": "Payee/merchant (optional)"},
    "label_compartido_pareja": {"es": "Compartido con pareja", "en": "Shared with partner"},
    "opt_compartido_no": {"es": "No compartido", "en": "Not shared"},
    "opt_compartido_pendiente": {
        "es": "Sí, pendiente de dividir (50/50 en Gastos Hogar)",
        "en": "Yes, pending split (50/50 in Household Expenses)",
    },
    "opt_compartido_saldado": {
        "es": "Sí, pero ya lo saldamos directamente",
        "en": "Yes, but we already settled it directly",
    },
    "err_falta_categoria": {"es": "Debes indicar una categoría.", "en": "You need to specify a category."},
    "success_tx_guardada": {"es": "Transacción guardada.", "en": "Transaction saved."},
    "info_necesitas_2_cuentas": {"es": "Necesitas al menos 2 cuentas para registrar una transferencia.", "en": "You need at least 2 accounts to record a transfer."},
    "label_desde": {"es": "Desde", "en": "From"},
    "label_hacia": {"es": "Hacia", "en": "To"},
    "label_monto_sale": {"es": "Monto que sale ({currency})", "en": "Amount going out ({currency})"},
    "label_monto_entra": {"es": "Monto que entra ({currency})", "en": "Amount coming in ({currency})"},
    "btn_guardar_transferencia": {"es": "Guardar transferencia", "en": "Save transfer"},
    "err_misma_cuenta": {"es": "La cuenta origen y destino no pueden ser la misma.", "en": "The source and destination accounts can't be the same."},
    "err_montos_mayores_cero": {"es": "Los montos deben ser mayores a 0.", "en": "The amounts must be greater than 0."},
    "success_transferencia_guardada": {"es": "Transferencia guardada.", "en": "Transfer saved."},
    "caption_n_transferencias": {"es": "{n} transferencias", "en": "{n} transfers"},

    # app_pages/presupuestos.py
    "page_title_presupuestos": {"es": "Presupuestos", "en": "Budgets"},
    "title_presupuestos": {"es": "🎯 Presupuestos", "en": "🎯 Budgets"},
    "subheader_real_vs_presupuesto": {"es": "Este mes: real vs. presupuesto", "en": "This month: actual vs. budget"},
    "caption_presupuesto_mes_vigente": {"es": "Mostrando el presupuesto vigente para {month}. Los gastos compartidos con pareja cuentan a tu 50%.", "en": "Showing the budget in force for {month}. Shared-couple expenses count at your 50%."},
    "subheader_presupuesto_hogar": {"es": "Presupuesto del hogar", "en": "Household budget"},
    "caption_presupuesto_hogar": {"es": "Gasto compartido completo de los dos este mes (sin dividir en 50%). BillyBot avisa a ambos al llegar al 80% y al pasarse.", "en": "The couple's full shared spend this month (not halved). BillyBot alerts you both at 80% and when you go over."},
    "info_sin_presupuesto_hogar": {"es": "Todavía no hay presupuesto del hogar.", "en": "No household budget yet."},
    "caption_hogar_te_pasaron": {"es": "⚠️ Se pasaron del presupuesto en {category} ({currency}).", "en": "⚠️ You went over the household budget on {category} ({currency})."},
    "caption_hogar_queda": {"es": "Quedan {amount}", "en": "{amount} left"},
    "info_sin_presupuestos": {"es": "Todavía no has configurado ningún presupuesto. Agrega uno abajo.", "en": "You haven't set up any budgets yet. Add one below."},
    "caption_te_pasaste": {"es": "⚠️ Te pasaste del presupuesto en {category} ({currency}).", "en": "⚠️ You went over budget on {category} ({currency})."},
    "subheader_configurar_presupuestos": {"es": "Configurar presupuestos", "en": "Set up budgets"},
    "caption_presupuesto_arrastre": {
        "es": "El presupuesto se arrastra a los meses siguientes hasta que lo cambies. Para cambiarlo desde un mes (ej. pasar a euros en septiembre), agrega uno nuevo con esa fecha 'Vigente desde'.",
        "en": "A budget carries forward to later months until you change it. To change it from a given month (e.g. switch to euros in September), add a new one with that 'Effective from' month.",
    },
    "label_vigente_desde": {"es": "Vigente desde (mes)", "en": "Effective from (month)"},
    "label_desde_mes": {"es": "desde", "en": "from"},
    "label_presupuesto_mensual": {"es": "Presupuesto mensual", "en": "Monthly budget"},
    "success_presupuesto_guardado": {"es": "Presupuesto guardado.", "en": "Budget saved."},
    "subheader_presupuestos_configurados": {"es": "Presupuestos configurados", "en": "Configured budgets"},
    "caption_sin_presupuestos": {"es": "Sin presupuestos todavía.", "en": "No budgets yet."},

    # app_pages/deudas.py
    "page_title_deudas": {"es": "Deudas", "en": "Debts"},
    "title_deudas": {"es": "🏛️ Deudas", "en": "🏛️ Debts"},
    "info_sin_deudas": {"es": "No tienes deudas activas registradas. Agrega una en la pestaña 'Nueva deuda'.", "en": "No active debts recorded. Add one in the 'New debt' tab."},
    "progress_pagado": {"es": "{pct:.1f}% del capital pagado", "en": "{pct:.1f}% of principal paid"},
    "metric_saldo_pendiente": {"es": "Saldo pendiente", "en": "Remaining balance"},
    "metric_cuota_mensual": {"es": "Cuota mensual", "en": "Monthly payment"},
    "metric_meses_restantes": {"es": "Meses restantes", "en": "Months remaining"},
    "metric_capital_pagado": {"es": "Capital pagado", "en": "Principal paid"},
    "btn_marcar_pagada": {"es": "Marcar como pagada", "en": "Mark as paid off"},
    "caption_sin_deudas_archivadas": {"es": "No hay deudas pagadas/archivadas.", "en": "No paid-off/archived debts."},
    "tab_nueva_deuda": {"es": "Nueva deuda", "en": "New debt"},
    "label_nombre_deuda": {"es": "Nombre de la deuda", "en": "Debt name"},
    "label_capital": {"es": "Capital (tu parte)", "en": "Principal (your share)"},
    "label_tasa_mensual": {"es": "Tasa mensual (%)", "en": "Monthly rate (%)"},
    "label_plazo_meses": {"es": "Plazo (meses)", "en": "Term (months)"},
    "label_seguro_mensual": {"es": "Seguro mensual (opcional)", "en": "Monthly insurance (optional)"},
    "label_fecha_inicio": {"es": "Fecha de inicio", "en": "Start date"},
    "success_deuda_guardada": {"es": "Deuda guardada.", "en": "Debt saved."},

    # app_pages/inversiones.py
    "page_title_inversiones": {"es": "Inversiones", "en": "Investments"},
    "title_inversiones": {"es": "📈 Pólizas de inversión", "en": "📈 Investment policies"},
    "info_sin_polizas": {"es": "No hay pólizas registradas. Agrega una en la pestaña 'Nueva póliza'.", "en": "No policies recorded. Add one in the 'New policy' tab."},
    "tab_estado_poliza": {"es": "Estado", "en": "Status"},
    "tab_valores_poliza": {"es": "Registrar valor", "en": "Record value"},
    "tab_aportes_poliza": {"es": "Aportes", "en": "Contributions"},
    "tab_nueva_poliza": {"es": "Nueva póliza", "en": "New policy"},
    "progress_hacia_vencimiento": {"es": "{pct:.1f}% del plazo recorrido", "en": "{pct:.1f}% of the term elapsed"},
    "metric_total_aportado": {"es": "Total aportado", "en": "Total contributed"},
    "metric_valor_actual": {"es": "Valor actual", "en": "Current value"},
    "metric_ganancia": {"es": "Ganancia / pérdida", "en": "Gain / loss"},
    "metric_rentabilidad_anual": {"es": "Rentabilidad anual", "en": "Annual return"},
    "metric_meses_para_pago": {"es": "Meses para el pago", "en": "Months to payout"},
    "metric_aportes": {"es": "N.º de aportes", "en": "Contributions"},
    "metric_vs_plan": {"es": "Valor vs. plan", "en": "Value vs. plan"},
    "metric_adherencia_aportes": {"es": "Aportado vs. esperado", "en": "Contributed vs. expected"},
    "caption_valor_al": {"es": "Valor al {date} ({days} días).", "en": "Value as of {date} ({days} days ago)."},
    "caption_valor_desactualizado": {"es": "⚠️ Este valor tiene {days} días. Actualízalo con el extracto para que el patrimonio y la rentabilidad sean reales.", "en": "⚠️ This value is {days} days old. Refresh it from the statement so net worth and return stay real."},
    "caption_sin_valor_actual": {"es": "Todavía no has registrado el valor de la cuenta. Sin ese dato solo se puede ver cuánto has aportado, no si el plan se está cumpliendo.", "en": "No account value recorded yet. Without it you can only see how much you've paid in, not whether the plan is on track."},
    "caption_esperado_segun_plan": {"es": "Comparado contra los aportes que asumía la proyección.", "en": "Compared against the contributions the projection assumed."},
    "caption_esperado_segun_prima": {"es": "Estimado con la prima actual por los meses transcurridos. Va a salir bajo: tus primas de los primeros años eran menores. Carga la proyección para una comparación real.", "en": "Estimated from the current premium over elapsed months. It will read low: your early premiums were smaller. Load the projection for a real comparison."},
    "info_sin_proyeccion": {"es": "Falta la proyección que te presentaron al vender la póliza. Pídesela a la aseguradora y cárgala en 'Registrar valor' (tipo: proyectado) para poder comparar plan vs. realidad.", "en": "The projection you were pitched is missing. Ask the insurer for it and load it under 'Record value' (kind: projected) to compare plan vs. reality."},
    "chart_title_poliza": {"es": "Aportes y valor", "en": "Contributions and value"},
    "chart_serie_aportado": {"es": "Aportado (acumulado)", "en": "Contributed (cumulative)"},
    "chart_serie_valor_real": {"es": "Valor real", "en": "Actual value"},
    "chart_serie_valor_proyectado": {"es": "Plan — escenario moderado", "en": "Plan — moderate scenario"},
    "chart_serie_valor_garantizado": {"es": "Plan — mínimo garantizado", "en": "Plan — guaranteed minimum"},
    "chart_serie_valor_historico": {"es": "Plan — escenario histórico", "en": "Plan — historical scenario"},
    "opt_valor_garantizado": {"es": "Proyectado — mínimo garantizado", "en": "Projected — guaranteed minimum"},
    "opt_valor_historico": {"es": "Proyectado — escenario histórico", "en": "Projected — historical scenario"},
    "label_tipo_valor": {"es": "Tipo de dato", "en": "Kind of reading"},
    "opt_valor_actual": {"es": "Valor real (del extracto)", "en": "Actual value (from statement)"},
    "opt_valor_proyectado": {"es": "Valor proyectado (del plan)", "en": "Projected value (from the plan)"},
    "label_valor": {"es": "Valor", "en": "Value"},
    "label_aportes_proyectados": {"es": "Aportes acumulados que asumía el plan (opcional)", "en": "Cumulative contributions the plan assumed (optional)"},
    "success_valor_guardado": {"es": "Valor guardado.", "en": "Value saved."},
    "subheader_valores_cargados": {"es": "Valores cargados", "en": "Recorded values"},
    "caption_sin_valores": {"es": "Sin valores registrados todavía.", "en": "No values recorded yet."},
    "subheader_historial_aportes": {"es": "Historial de aportes", "en": "Contribution history"},
    "caption_sin_aportes": {"es": "Sin aportes registrados todavía.", "en": "No contributions recorded yet."},
    "btn_importar_del_ledger": {"es": "Importar aportes del ledger", "en": "Import contributions from the ledger"},
    "caption_importar_del_ledger": {"es": "Trae los gastos registrados en la categoría de la póliza que todavía no estén en este historial. Es seguro repetirlo.", "en": "Pulls expenses logged in the policy's category that aren't in this history yet. Safe to repeat."},
    "success_aportes_importados": {"es": "{n} aporte(s) importado(s).", "en": "{n} contribution(s) imported."},
    "info_sin_aportes_nuevos": {"es": "No había aportes nuevos que importar.", "en": "No new contributions to import."},
    "label_fecha_aporte": {"es": "Fecha del aporte", "en": "Contribution date"},
    "success_aporte_guardado": {"es": "Aporte guardado.", "en": "Contribution saved."},
    "err_aporte_duplicado": {"es": "Ese aporte ya estaba registrado.", "en": "That contribution was already recorded."},
    "label_nombre_poliza": {"es": "Nombre de la póliza", "en": "Policy name"},
    "label_aseguradora": {"es": "Aseguradora", "en": "Insurer"},
    "label_numero_poliza": {"es": "Número de póliza", "en": "Policy number"},
    "label_prima_mensual": {"es": "Prima mensual", "en": "Monthly premium"},
    "label_fecha_vencimiento": {"es": "Fecha del pago prometido (opcional)", "en": "Promised payout date (optional)"},
    "label_pago_esperado": {"es": "Monto prometido (opcional)", "en": "Promised amount (optional)"},
    "label_categoria_prima": {"es": "Categoría de la prima", "en": "Premium category"},
    "success_poliza_guardada": {"es": "Póliza guardada.", "en": "Policy saved."},
    "col_kind": {"es": "tipo", "en": "kind"},
    "col_value": {"es": "valor", "en": "value"},
    "col_as_of": {"es": "fecha", "en": "as of"},
    "col_payment_date": {"es": "fecha", "en": "date"},

    # app_pages/resumen.py — investment policies block
    "subheader_polizas_inversion": {"es": "🛡️ Pólizas de inversión", "en": "🛡️ Investment policies"},

    # app_pages/gastos_hogar.py
    "page_title_gastos_hogar": {"es": "Gastos del hogar", "en": "Household expenses"},
    "title_gastos_hogar": {"es": "🏠 Gastos del hogar", "en": "🏠 Household expenses"},
    "label_pagado_por": {"es": "Pagado por", "en": "Paid by"},
    "caption_gastos_hogar_intro": {
        "es": "El balance real de gastos compartidos 50/50 con {partner}. Sus gastos "
              "llegan solos desde el bot de Telegram; los tuyos se marcan con la "
              "casilla 'Compartido con pareja' al agregar una transacción en "
              "Transacciones.",
        "en": "The real balance of expenses split 50/50 with {partner}. Their expenses "
              "arrive automatically from the Telegram bot; yours are marked with "
              "the 'Shared with partner' checkbox when adding a transaction in "
              "Transactions.",
    },
    "info_sin_gastos_compartidos": {
        "es": "Todavía no hay gastos compartidos registrados. Ve a Transacciones → "
              "Agregar transacción y marca la casilla 'Compartido con pareja "
              "(50/50)', o pídele a {partner} que le escriba al bot.",
        "en": "No shared expenses recorded yet. Go to Transactions → Add "
              "transaction and check 'Shared with partner (50/50)', or ask "
              "{partner} to text the bot.",
    },
    "label_mes": {"es": "Mes", "en": "Month"},
    "metric_total_compartido": {"es": "Total compartido", "en": "Total shared"},
    "info_le_debe": {"es": "**{owed_by}** le debe a **{other}** {amount}.", "en": "**{owed_by}** owes **{other}** {amount}."},
    "success_cuentas_iguales": {"es": "Cuentas iguales — nadie le debe a nadie.", "en": "Even — nobody owes anybody."},
    "caption_balance_no_rastreado": {
        "es": "El seguimiento del balance compartido empieza en {start}; los gastos "
              "de antes no se resumen arriba (se saldaron de otra forma), pero sí "
              "aparecen listados abajo.",
        "en": "Shared-balance tracking starts {start}; expenses from before that "
              "aren't summarized above (they were settled another way), but do "
              "show up in the list below.",
    },

    # app_pages/reportes.py
    "page_title_reportes": {"es": "Reportes", "en": "Reports"},
    "title_reportes": {"es": "📊 Reportes", "en": "📊 Reports"},
    "info_sin_datos_reportes": {"es": "Todavía no hay datos suficientes para generar reportes.", "en": "Not enough data yet to generate reports."},
    "subheader_gasto_por_categoria": {"es": "Gasto por categoría ({currency})", "en": "Spend by category ({currency})"},
    "caption_sin_gastos_moneda": {"es": "Sin gastos registrados en esta moneda.", "en": "No expenses recorded in this currency."},
    "chart_label_gasto": {"es": "Gasto ({currency})", "en": "Spend ({currency})"},
    "subheader_ingresos_vs_gastos": {"es": "Ingresos vs. gastos por mes ({currency})", "en": "Income vs. expenses by month ({currency})"},
    "caption_sin_tendencia": {"es": "Sin movimientos suficientes para mostrar una tendencia.", "en": "Not enough transactions to show a trend."},
    "chart_label_mes": {"es": "Mes", "en": "Month"},
    "chart_label_monto": {"es": "Monto ({currency})", "en": "Amount ({currency})"},
}


# English category/subcategory name -> Spanish. Categories are stored in
# English (see CLAUDE.md); this is a display-only translation, never
# written back to the database. Generated from the full taxonomy in
# scripts/legacy/migrate_categories.py plus the Meals/Candies subcategories added
# under Travel afterward.
CATEGORY_ES: dict[str, str] = {
    # Top-level
    "Food & Dining": "Comida y restaurantes",
    "Transportation": "Transporte",
    "Sports & Fitness": "Deporte y ejercicio",
    "Health & Medical": "Salud",
    "Personal Care & Beauty": "Cuidado personal y belleza",
    "Housing & Home": "Vivienda y hogar",
    "Shopping": "Compras",
    "Entertainment & Leisure": "Entretenimiento y ocio",
    "Travel": "Viajes",
    "Subscriptions & Software": "Suscripciones y software",
    "Pets": "Mascotas",
    "Gifts & Giving": "Regalos y donaciones",
    "Education & Development": "Educación y desarrollo",
    "Insurance": "Seguros",
    "Fees, Taxes & Professional Services": "Comisiones, impuestos y servicios profesionales",
    "Loans": "Préstamos",
    "Business": "Negocio",
    "Work Expenses (Reimbursable)": "Gastos de trabajo (reembolsables)",
    "Savings & Investments": "Ahorros e inversiones",
    "Reimbursements & Settlements": "Reembolsos y cruces",
    "Income": "Ingresos",
    "Miscellaneous": "Varios",
    # Food & Dining
    "Restaurants": "Restaurantes",
    "Groceries": "Mercado",
    "Coffee shops": "Cafés",
    "Bars & drinks": "Bares y tragos",
    "Sweets & snacks": "Dulces y snacks",
    # Transportation
    "Rideshare & taxi": "Taxi y apps de transporte",
    "Public transit": "Transporte público",
    "Tolls": "Peajes",
    "Parking": "Parqueadero",
    "Fuel": "Gasolina",
    "Vehicle maintenance & registration": "Mantenimiento y trámites del carro",
    "Vehicle insurance": "Seguro del vehículo",
    # Sports & Fitness
    "Cycling": "Ciclismo",
    "Running": "Running",
    "Gym & training": "Gimnasio y entrenamiento",
    "Swimming": "Natación",
    "Yoga": "Yoga",
    "Outdoor & hiking": "Aire libre y caminatas",
    "Recovery & massage": "Recuperación y masajes",
    # Health & Medical
    "Doctor & exams": "Médico y exámenes",
    "Dental": "Odontología",
    "Mental health": "Salud mental",
    "Medications & pharmacy": "Medicamentos y droguería",
    "Prepaid healthcare plan": "Medicina prepagada",
    # Personal Care & Beauty
    "Hair - medical treatment": "Cabello - tratamiento médico",
    "Hair - styling & grooming": "Cabello - peinado y cuidado",
    "Skincare & face": "Cuidado facial",
    "Nails": "Uñas",
    "Makeup": "Maquillaje",
    "Spa & beauty treatments": "Spa y tratamientos de belleza",
    # Housing & Home
    "Rent, mortgage & property tax": "Arriendo, hipoteca y predial",
    "Home goods & maintenance": "Artículos y mantenimiento del hogar",
    "Cleaning services": "Servicio de aseo",
    "Phone & internet": "Celular e internet",
    "Utilities": "Servicios públicos",
    # Shopping
    "Clothing & footwear": "Ropa y calzado",
    "Accessories & jewelry": "Accesorios y joyería",
    "Electronics": "Electrónica",
    "Stationery & general merchandise": "Papelería y varios",
    # Entertainment & Leisure
    "Movies & culture": "Cine y cultura",
    "Nightlife & parties": "Rumba y fiestas",
    "Music & festivals": "Música y festivales",
    "Hobbies & games": "Hobbies y juegos",
    "Weed": "Weed",
    "Art & creative classes": "Arte y clases creativas",
    "Books & media": "Libros y medios",
    # Travel
    "Flights": "Vuelos",
    "Lodging": "Alojamiento",
    "Tours & activities": "Tours y actividades",
    "Meals": "Comidas",
    "Candies": "Dulces",
    "Entertainment": "Entretenimiento",
    # Subscriptions & Software
    "Apps & streaming": "Apps y streaming",
    # Pets
    "Pet supplies & food": "Alimento y artículos para mascotas",
    "Pet health & vet": "Salud y veterinario de mascotas",
    "Pet daycare & boarding": "Guardería y hospedaje de mascotas",
    # Gifts & Giving
    "Gifts given": "Regalos dados",
    "Family support": "Apoyo a la familia",
    "Donations": "Donaciones",
    # Education & Development
    "Courses & programs": "Cursos y programas",
    # Insurance
    "Health & travel insurance": "Seguro médico y de viaje",
    # Fees, Taxes & Professional Services
    "Bank & card fees": "Comisiones bancarias y de tarjeta",
    "Taxes": "Impuestos",
    "Property tax": "Impuesto predial",
    "Professional services": "Servicios profesionales",
    # Loans
    "Loans given & repaid": "Préstamos dados y pagados",
    "Loan payments (I owe)": "Pagos de préstamos (mi deuda)",
    # Business
    "Product costs": "Costo de producto",
    "Supplies & materials": "Insumos y materiales",
    "Marketing & ads": "Marketing y publicidad",
    "Software & tools": "Software y herramientas",
    "Sales income": "Ingresos por venta",
    # Work Expenses (Reimbursable)
    "Equipment & supplies": "Equipo e insumos",
    "Business travel": "Viajes de trabajo",
    # Savings & Investments
    "Retirement & pension": "Pensión y jubilación",
    "Investment gains": "Ganancias de inversión",
    "Life insurance": "Seguro de vida",
    # Reimbursements & Settlements
    "Trip & event splits": "Cuotas de viajes y eventos",
    "Meal & outing splits": "Cuotas de comidas y salidas",
    "Other paybacks": "Otras devoluciones",
    # Income
    "Salary & invoices": "Salario y facturas",
    "Interest & dividends": "Intereses y dividendos",
    "Gifts received": "Regalos recibidos",
    "Refunds": "Reembolsos",
    # Miscellaneous
    "Admin & documents": "Trámites y documentos",
    "Other": "Otro",
}

