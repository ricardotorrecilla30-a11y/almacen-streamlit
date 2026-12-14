    with conectar() as con:
        filas=con.execute('SELECT id,motivo,activo FROM catalogo_motivos_reposicion ORDER BY motivo').fetchall()
    st.dataframe([{'ID':i,'Motivo':m,'Activo':bool(a)} for i,m,a in filas],hide_index=True,use_container_width=True)
    with st.form('nuevo_motivo'):
        nombre=st.text_input('Nuevo motivo *')
        if st.form_submit_button('Agregar motivo'):
            if not nombre.strip(): st.error('Escribe un motivo.')
            else:
                try:
                    with conectar() as con: con.execute('INSERT INTO catalogo_motivos_reposicion(motivo) VALUES(?)',(nombre.strip(),))
                    registrar_bitacora('Reposiciones','Nuevo motivo',nombre.strip());st.rerun()
                except sqlite3.IntegrityError: st.error('Ese motivo ya existe.')
    if filas:
        seleccionado=st.selectbox('Activar/desactivar motivo',filas,format_func=lambda r:f'{r[1]} — {"Activo" if r[2] else "Inactivo"}')
        if st.button('Cambiar estado'):
            with conectar() as con: con.execute('UPDATE catalogo_motivos_reposicion SET activo=? WHERE id=?',(0 if seleccionado[2] else 1,seleccionado[0]))
            registrar_bitacora('Reposiciones','Estado motivo',seleccionado[1]);st.rerun()

elif opcion == "💾 Respaldos":
    st.title('💾 Respaldo de la base de datos')
    st.info('Se genera un respaldo diario en la carpeta respaldos_tng, junto a la base de datos. Mantén también copias en una ubicación segura distinta.')
    if st.button('Crear respaldo ahora'):
        destino=Path(DB_NAME).resolve().parent/'respaldos_tng';destino.mkdir(exist_ok=True)
        ruta=destino/('tng_uniformes_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.db')
        with conectar() as origen, sqlite3.connect(str(ruta)) as copia: origen.backup(copia)
        st.success(f'Respaldo creado: {ruta.name}')
        registrar_bitacora('Respaldos','Respaldo manual',ruta.name)
    ruta=respaldo_automatico()
    st.caption(f'Respaldo diario: {ruta.name}')
    st.download_button('Descargar respaldo diario',data=ruta.read_bytes(),file_name=ruta.name,mime='application/octet-stream')

elif opcion == "🔔 Notificaciones":
    st.title('🔔 Centro de notificaciones')
    with conectar() as con:
        bajas=con.execute('SELECT nombre,talla,existencia,minimo FROM prendas WHERE activo=1 AND existencia<=minimo ORDER BY existencia').fetchall()
        solicitudes=con.execute("SELECT estado,COUNT(*) FROM solicitudes_almacen WHERE estado NOT IN ('Entregada','Rechazada','Cancelada') GROUP BY estado").fetchall()
        proximas=calcular_proximas_dotaciones(con)
    st.subheader('Existencias bajas')
    if bajas: st.dataframe([{'Prenda':n,'Talla':t,'Existencia':e,'Mínimo':m} for n,t,e,m in bajas],hide_index=True,use_container_width=True)
    else: st.success('Sin alertas de inventario bajo.')
    st.subheader('Solicitudes abiertas')
    st.write(dict(solicitudes) if solicitudes else 'No hay solicitudes abiertas.')
    st.subheader('Dotaciones vencidas o próximas en 30 días')
    limite=date.today()+timedelta(days=30)
    alertas=[r for r in proximas if r['Próxima fecha']!='Por definir' and r['Próxima fecha']<=limite.isoformat()]
    if alertas:
        st.dataframe(alertas, use_container_width=True, hide_index=True)
    else:
        st.success('Sin dotaciones próximas identificadas.')

elif opcion == "📊 Indicadores KPI":
    st.title('📊 Indicadores de gestión')
    with conectar() as con:
        activos=con.execute('SELECT COUNT(*) FROM empleados WHERE activo=1').fetchone()[0]
        prendas=con.execute('SELECT COUNT(*) FROM prendas WHERE activo=1').fetchone()[0]
        bajas=con.execute('SELECT COUNT(*) FROM prendas WHERE activo=1 AND existencia<=minimo').fetchone()[0]
        pendientes=con.execute("SELECT COUNT(*) FROM solicitudes_almacen WHERE estado NOT IN ('Entregada','Rechazada','Cancelada')").fetchone()[0]
        entregadas=con.execute('SELECT COALESCE(SUM(cantidad),0) FROM entregas').fetchone()[0]
        total=con.execute('SELECT COUNT(*) FROM solicitudes_almacen').fetchone()[0]
        completas=con.execute("SELECT COUNT(*) FROM solicitudes_almacen WHERE estado='Entregada'").fetchone()[0]
    c1,c2,c3=st.columns(3)
    c1.metric('Trabajadores activos',activos);c2.metric('Prendas en catálogo',prendas);c3.metric('Prendas con alerta',bajas)
    c4,c5,c6=st.columns(3)
    c4.metric('Solicitudes abiertas',pendientes);c5.metric('Unidades entregadas (histórico)',entregadas);c6.metric('Solicitudes completadas',f'{completas}/{total}')
    st.metric('Porcentaje de solicitudes completadas',f'{(100*completas/total):.1f}%' if total else 'Sin datos')
    st.caption('Los KPI se calculan a partir de los registros de la base de datos; no son valores simulados.')

# ============================================================
# BITÁCORA
# ============================================================
elif opcion == "📝 Bitácora":

    st.title("📝 Bitácora de acciones")
    st.write("Historial de acciones importantes realizadas dentro del sistema.")

    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT id, fecha, usuario, rol, modulo, accion, detalle
        FROM bitacora
        ORDER BY datetime(fecha) DESC, id DESC
        LIMIT 1000
    """)
    bitacora_data = cursor.fetchall()
    conexion.close()

    import pandas as pd
    df_b = pd.DataFrame(bitacora_data, columns=["Folio","Fecha","Usuario","Rol","Módulo","Acción","Detalle"])

    if df_b.empty:
        st.info("Todavía no hay acciones registradas en la bitácora.")
    else:
        usuarios = ["Todos"] + sorted(df_b["Usuario"].dropna().unique().tolist())
        modulos = ["Todos"] + sorted(df_b["Módulo"].dropna().unique().tolist())
        c1, c2 = st.columns(2)
        with c1:
            filtro_usuario = st.selectbox("Usuario", usuarios, key="bit_usuario")
        with c2:
            filtro_modulo = st.selectbox("Módulo", modulos, key="bit_modulo")

        vista = df_b.copy()
        if filtro_usuario != "Todos":
            vista = vista[vista["Usuario"] == filtro_usuario]
        if filtro_modulo != "Todos":
            vista = vista[vista["Módulo"] == filtro_modulo]

        st.metric("Acciones encontradas", len(vista))
        st.dataframe(vista, use_container_width=True, hide_index=True)
        st.download_button("📥 Descargar bitácora CSV", vista.to_csv(index=False).encode("utf-8-sig"), "bitacora.csv", "text/csv", use_container_width=True)
