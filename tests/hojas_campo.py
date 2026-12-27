"""Hojas típicas del campo, escritas a mano, con varios desórdenes juntos y con números y categorías.

Uso: python tests/hojas_campo.py [nombre]
Cada una: (hoja, filas que debe tener ya ordenada, columnas que deben estar, otra comprobación o None).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from allichay import motor
from allichay.forma import acomodar

HOJAS = {
    "subtitulo+meses":("Variedad;Ene;Feb;Mar\nCosta;;;\nYungay;12;14;13\nCanchán;11;10;14\nSierra;;;\nYungay;9;12;12\nCanchán;8;9;10",12,["mes"],None),
    "subtitulo+cortes+total":("Tratamiento;1er corte;2do corte;Total\nLote A;;;\nT1;12;14;26\nT2;11;10;21\nLote B;;;\nT1;9;12;21\nT2;8;9;17",8,["corte"],None),
    "relleno+anios+promedio":("Zona;Variedad;2021;2022;2023;Promedio\nNorte;Yungay;12;14;13;13\n;Canchán;11;10;14;11.7\nSur;Yungay;9;12;12;11\n;Canchán;8;9;10;9",12,["zona","anio"],lambda t:t["zona"].notna().all()),
    "dos_medidas_por_corte":("Tratamiento;1er corte altura;1er corte peso;2do corte altura;2do corte peso\nT1;30;12.1;34;13\nT2;31;11.2;36;12\nT3;29;10.5;33;11",6,["corte","altura","peso"],None),
    "cabecera_doble_cortes":("Tratamiento;1er corte;;2do corte;\n;Altura;Peso;Altura;Peso\nT1;30;12.1;34;13\nT2;31;11.2;36;12\nT3;29;10.5;33;11",6,["altura","peso"],None),
    "cabecera_doble_fechas":("Parcela;12/03/2024;;26/03/2024;\n;Incidencia;Severidad;Incidencia;Severidad\n1;30;12;34;13\n2;31;11;36;12\n3;29;10;33;11",6,["incidencia","severidad"],None),
    "cabecera_doble_dds":("Variedad;30 dds;;60 dds;\n;Altura;Hojas;Altura;Hojas\nYungay;30;12;54;23\nCanchán;31;11;56;22\nÚnica;29;10;53;21",6,["altura","hojas"],None),
    "rep_y_dds":("Tratamiento;Rep;15 dds;30 dds;45 dds\nT1;1;5;12;20\n;2;6;13;21\nT2;1;4;11;19\n;2;5;12;22",12,["tratamiento","rep"],lambda t:t["tratamiento"].notna().all()),
    "categorias_por_fecha":("Planta;Semana 1;Semana 2;Semana 3\n1;sana;sana;enferma\n2;sana;enferma;enferma\n3;sana;sana;sana\n4;enferma;enferma;muerta",12,["semana"],None),
    "total_por_grupo+rellenar":("Zona;Finca;Área;Rendimiento\nNorte;A;10;5.1\n;B;12;4.8\nTotal Norte;;22;9.9\nSur;C;5;6.0\n;D;9;5.5\nTotal Sur;;14;11.5\nTotal general;;36;21.4",4,["zona","finca"],lambda t:t["zona"].astype(str).tolist()==["Norte","Norte","Sur","Sur"]),
    "subtotal_sin_nombre":("Zona;Finca;Área\nNorte;A;10\nNorte;B;12\nSubtotal;;22\nSur;C;5\nSur;D;9\nSubtotal;;14",4,["zona","finca"],None),
    "titulo+nota+unidades":("Ensayo de papa 2024;;\n;;\nVariedad;Altura (cm);Peso (kg)\nYungay;30 cm;1.2 kg\nCanchán;31 cm;1.4 kg\nÚnica;29 cm;1.1 kg\nFuente: campo;;",3,["variedad"],None),
    "clima+unidad":("Variable;Unidad;Ene;Feb;Mar;Abr\nTemperatura;°C;18;18.5;17;16\nPrecipitación;mm;120;135;98;40\nHumedad relativa;%;78;80;76;70",4,["mes"],None),
    "clima+anios":("Año;Variable;Ene;Feb;Mar\n2022;Temperatura;18;18.5;17\n2022;Lluvia;120;135;98\n2023;Temperatura;18.2;18.4;17.3\n2023;Lluvia;110;125;99",6,["mes","temperatura","lluvia"],None),
    "larga_variables":("Parcela;Variable;Valor\n1;Altura;30\n1;Peso;1.2\n2;Altura;31\n2;Peso;1.4\n3;Altura;29\n3;Peso;1.1",3,["altura","peso"],None),
    "suelo_profundidad":("Lote;pH 0-20;pH 20-40;MO 0-20;MO 20-40\nA;5.1;5.3;3.2;2.1\nB;5.4;5.6;3.5;2.4\nC;5.0;5.2;3.0;2.0",6,["ph","mo"],None),
    "dosis_en_columnas":("Bloque;0 kg/ha;50 kg/ha;100 kg/ha\nI;4.1;5.2;6.0\nII;4.3;5.1;6.2\nIII;4.0;5.4;6.1",9,["bloque"],None),
    "trat_en_columnas":("Bloque;T1;T2;T3;T4\n1;12;14;13;15\n2;11;13;12;16\n3;13;15;14;17",12,["bloque","tratamiento"],None),
    "trat_rep_en_columnas":("Variable;T1R1;T1R2;T2R1;T2R2\nAltura;30;31;34;35\nPeso;1.2;1.3;1.5;1.6",4,["altura","peso","tratamiento"],None),
    "si_no":("Encuestado;Usa riego;Usa abono;Usa semilla certificada\n1;sí;no;sí\n2;no;no;sí\n3;sí;sí;no",3,["encuestado"],None),
    "marcas_x":("Planta;Sana;Enferma;Muerta\n1;x;;\n2;;x;\n3;x;;\n4;;;x\n5;x;;",5,["planta"],None),
    "dbca_rep_filas":("Tratamiento;Bloque I;Bloque II;Bloque III\nTestigo;12;13;11\nUrea;18;19;17\nGuano;16;15;17",9,["tratamiento","bloque"],None),
    "dos_tablas_medida":("Altura;;;\nTratamiento;R1;R2;R3\nT1;30;31;29\nT2;35;36;34\n;;;\nPeso;;;\nTratamiento;R1;R2;R3\nT1;1.2;1.3;1.1\nT2;1.6;1.5;1.7",6,["altura","peso"],None),
    "mazorca_severidad_cat":("Variedad;Planta;Severidad 7 dds;Severidad 14 dds;Severidad 21 dds\nA;1;leve;leve;severa\nA;2;nula;leve;leve\nB;1;nula;nula;leve\nB;2;leve;severa;severa",12,["variedad","planta","severidad"],None),
    "fecha_iso":("Parcela;2024-03-01;2024-03-15;2024-03-30\n1;5;9;14\n2;6;10;15\n3;4;8;13",9,["fecha"],None),
    "unidad_en_fila":("Tratamiento;Altura;Peso\n;cm;g\nT1;30;12\nT2;31;14\nT3;33;15",3,["tratamiento"],None),
    "animales_pesos":("Animal;Sexo;Peso semana 1;Peso semana 2;Peso semana 3\n1;macho;300;340;390\n2;hembra;280;310;350\n3;macho;310;350;400",9,["animal","sexo","semana"],None),
    "promedio_por_trat":("Tratamiento;Rep;Altura\nT1;1;30\nT1;2;32\nPromedio T1;;31\nT2;1;35\nT2;2;37\nPromedio T2;;36",4,["tratamiento","rep"],None),
    "acostada_trat":("Tratamiento;T1;T2;T3;T4\nAltura (cm);30;35;33;31\nPeso (g);12;15;14;13\nNúmero de hojas;8;10;9;9",4,["tratamiento"],None),
    "plagas_presencia":("Lote;Pulgón;Trips;Mosca blanca\n1;sí;no;no\n2;no;sí;no\n3;sí;sí;no",3,["lote"],None),
    "concentraciones":("Repetición;0 ppm;100 ppm;200 ppm;400 ppm\n1;80;75;60;30\n2;82;74;61;33\n3;79;77;58;29",12,["repeticion"],None),
    "anio_medidas":("Finca;Rendimiento 2021;Rendimiento 2022;Costo 2021;Costo 2022\nA;5;6;100;110\nB;4;5;90;95\nC;6;7;120;130",6,["rendimiento","costo","anio"],None),
    "cabecera_doble_medida_fecha":("Variedad;Altura;;;Hojas;;\n;15 dds;30 dds;45 dds;15 dds;30 dds;45 dds\nA;10;20;30;4;6;8\nB;11;22;31;5;7;9\nC;9;19;28;4;6;7",9,["variedad","altura","hojas"],None),
    "notas_arriba_abajo":("Evaluación de frijol;;;\nResponsable: equipo de campo;;;\nParcela;Variedad;Vainas;Color\n1;A;12;rojo\n2;B;14;negro\n3;A;11;rojo\nNota: se perdió la parcela 4;;;",3,["parcela","variedad","vainas","color"],None),
    "larga_unidad":("Muestra;Parámetro;Unidad;Resultado\nM1;pH;;5.6\nM1;Fósforo;ppm;12\nM1;Potasio;ppm;150\nM2;pH;;6.1\nM2;Fósforo;ppm;9\nM2;Potasio;ppm;130",2,["muestra","ph"],None),
    "var_rep":("Tratamiento;Variable;R1;R2;R3\nT1;Altura;30;31;29\nT1;Peso;1.2;1.3;1.1\nT2;Altura;35;36;34\nT2;Peso;1.6;1.5;1.7",6,["tratamiento","altura","peso"],None),
    "semestres":("Zona;I Semestre;II Semestre\nNorte;120;130\nSur;110;115\nCentro;90;99",6,["zona"],None),
    "suelo_horizontes":("Perfil;Horizonte;Profundidad;pH;Color\nP1;A;0-20;5.1;pardo\n;B;20-45;5.4;rojizo\nP2;A;0-15;5.6;negro\n;B;15-50;5.9;pardo",4,["perfil","horizonte"],lambda t:t["perfil"].notna().all()),
    "trat_dosis_combinada":("Fertilizante;Dosis;Rep 1;Rep 2;Rep 3;Prom.\nUrea;50;12;13;12;12.3\n;100;15;16;15;15.3\nGuano;50;11;12;11;11.3\n;100;13;14;14;13.7",12,["fertilizante","dosis"],lambda t:t["fertilizante"].notna().all()),
    "germinacion_dias":("Especie;Día 3;Día 5;Día 7;Total\nQuinua;10;20;5;35\nKiwicha;8;22;6;36\nTarwi;2;12;15;29",9,["especie","dia"],None),
    "encuesta_likert":("Persona;Edad;P1;P2;P3\n1;34;4;5;3\n2;45;3;4;4\n3;29;5;5;2",3,["persona","edad"],None),
    "catacion":("Muestra;Juez 1;Juez 2;Juez 3\nM1;84;85;83\nM2;80;81;82\nM3;86;88;87",9,["muestra","juez"],None),
    "repetida_tres_bloques":("Bloque 1;;\nVariedad;Altura;Peso\nA;30;12\nB;31;13\n;;\nBloque 2;;\nVariedad;Altura;Peso\nA;29;11\nB;33;14",4,["bloque","variedad"],None),
    "tejido_nutriente":("Tejido;N (%);P (%);K (%)\nHoja;3.1;0.3;2.2\nTallo;1.2;0.2;1.9\nRaíz;0.9;0.1;1.1",3,["tejido"],lambda t:len(t.columns)==4),
    "clima_estacion":("Estación;Variable;2021;2022;2023\nE1;Temperatura;18;19;18\nE1;Lluvia;800;750;820\nE2;Temperatura;15;16;15\nE2;Lluvia;900;880;910",6,["temperatura","lluvia"],None),
    "arroz_nitrogeno":("Dosis N;Bloque;Rendimiento;Panojas\n0;I;4.1;210\n0;II;4.3;215\n60;I;5.6;260\n60;II;5.8;255\n120;I;6.9;300\n120;II;7.1;310",6,["dosis_n","bloque","rendimiento"],None),
    "cuyes_semanas":("Dieta;Cuy;Inicial;Sem 1;Sem 2;Sem 3\nA;1;300;340;390;450\nA;2;310;350;400;455\nB;3;295;330;370;420\nB;4;305;338;380;431",12,["dieta","cuy","semana"],None),
    "leche_ordeño":("Vaca;Mañana;Tarde\nLola;8;6\nMora;9;7\nEstrella;7;5",3,["vaca","manana","tarde"],None),
    "titulo_y_total_final":("PRODUCCIÓN 2023;;\nCultivo;Área (ha);Producción (t)\nMaíz;10;50\nPapa;5;80\nTrigo;8;20\nTOTAL;23;150",3,["cultivo"],None),
    "poscosecha_dias":("Tratamiento;Rep;Firmeza día 0;Firmeza día 5;Brix día 0;Brix día 5\nCera;1;50;40;12;13\nCera;2;51;42;12.1;13.2\nControl;1;49;30;11.9;14\nControl;2;50;31;12;14.1",8,["tratamiento","rep","firmeza","brix"],None),
    "malezas_especies":("Parcela;Fecha;Especie;Conteo\n1;01/02/2024;Bidens;5\n;;Cyperus;8\n2;01/02/2024;Bidens;3\n;;Cyperus;9",4,["parcela","fecha","especie","conteo"],lambda t:t["parcela"].notna().all()),
    "suelos_lab":("Código;pH;C.E.;M.O.;P;K;Arena;Limo;Arcilla;Clase\nS1;5.6;0.2;3.1;12;150;40;35;25;Franco\nS2;6.1;0.3;2.5;9;130;55;25;20;Franco arenoso",2,["codigo","ph","clase"],None),
    "vacios_nd":("Árbol;Altura;DAP;Estado\n1;12.1;30;vivo\n2;n.d.;s/d;muerto\n3;10.4;25;vivo",3,["arbol","altura"],lambda t:t["altura"].isna().sum()==1),
    "dos_lado_a_lado":("Planta;Altura;;Planta;Altura\n1;30;;4;33\n2;31;;5;34\n3;29;;6;32",6,["planta","altura"],None),
    "factorial_doble":("Riego;Goteo;;Surco;\nVariedad;A;B;A;B\nRep 1;5;6;4;5\nRep 2;5.2;6.1;4.1;4.9",8,[],None),
    "meses_por_anio":("Mes;2021;2022;2023\nEnero;100;110;120\nFebrero;90;95;99\nMarzo;80;85;88",9,["mes","anio"],None),
    "precio_mercados":("Producto;Mercado Norte;Mercado Sur;Mercado Central\nPapa;1.2;1.1;1.3\nMaíz;2.0;1.9;2.1",2,["producto"],None),
    "cualitativa_grado":("Accesión;Color de flor;Hábito;Resistencia\nA1;blanca;erecto;alta\nA2;morada;postrado;baja\nA3;blanca;erecto;media",3,["accesion","color_de_flor"],None),
    "subtitulos_mayus":("Insumo;Cantidad;Costo\nFERTILIZANTES;;\nUrea;10;250\nGuano;20;180\nPESTICIDAS;;\nAzufre;5;90\nCobre;3;75",4,["insumo","cantidad","costo"],None),
    "incidencia_evaluacion":("Variedad;Eval 1;Eval 2;Eval 3;Eval 4\nA;5;10;15;20\nB;3;6;9;12\nC;8;16;24;32",12,["variedad"],None),
    "lote_corrida":("Lote A;;\nPlanta;Altura;Hojas\n1;30;8\n2;31;9\n;;\nLote B;;\nPlanta;Altura;Hojas\n1;28;7\n2;27;8",4,["planta","altura","hojas"],None),
    "media_y_cv_pie":("Tratamiento;Rendimiento;Calidad\nT1;5.1;alta\nT2;6.2;media\nT3;4.8;baja\nPromedio;5.4;\nCV (%);13.6;",3,["tratamiento","rendimiento"],None),
    "fecha_hora_sensor":("Fecha;Hora;Temp aire;Temp suelo;HR\n01/03/2024;06:00;12.1;14.2;90\n01/03/2024;12:00;22.4;18.3;55\n02/03/2024;06:00;11.8;14.0;92",3,["fecha","hora"],None),
    "ph_por_dia_trat":("Día;Control;Ácido láctico;Ácido acético\n0;6.5;6.4;6.5\n3;6.2;5.1;5.4\n6;6.0;4.3;4.8",3,["dia"],None),
    "tamano_calibre":("Huerto;Calibre 40-50;Calibre 50-60;Calibre 60-70\nH1;10;30;20\nH2;12;28;22\nH3;9;33;18",9,["huerto"],None),
    "insecto_estado":("Trampa;Semana;Adultos;Larvas;Huevos\n1;1;5;10;30\n1;2;8;12;25\n2;1;4;9;28\n2;2;7;14;22",4,["trampa","semana","adultos"],None),
    "parcela_dividida":("Riego;Nitrógeno;Bloque 1;Bloque 2;Bloque 3\nSí;0;4;4.2;4.1\n;50;5;5.2;5.1\nNo;0;3;3.1;3.2\n;50;3.6;3.8;3.7",12,["riego","nitrogeno","bloque"],lambda t:t["riego"].notna().all()),
    "unidad_en_celda":("Muestra;Peso;Volumen\nA;12 g;30 ml\nB;14 g;32 ml\nC;13 g;29 ml",3,["muestra"],lambda t:t.iloc[:,1].sum()==39),
    "coma_decimal":("Clon;Taza;Altura\nC1;84,5;1,20\nC2;82,25;1,35\nC3;86,0;1,10",3,["clon","taza"],lambda t:abs(t["taza"].sum()-252.75)<.01),
    "colmena_mes_medida":("Colmena;Marzo;;Abril;\n;Miel;Cera;Miel;Cera\n1;10;1;12;1.2\n2;9;0.8;11;1.1\n3;12;1.3;14;1.5",6,["colmena","mes","miel","cera"],None),
    "hojas_por_nivel":("Planta;Hoja superior;Hoja media;Hoja inferior\n1;30;28;20\n2;32;27;22\n3;31;29;21",3,["planta"],None),
    "agricultor_si":("Agricultor;Distrito;¿Usa riego?;Área\nJuan;Lamas;Sí;2.5\nRosa;Lamas;No;1.0\nLuis;Tabalosos;Sí;3.2",3,["agricultor","distrito"],None),
    "tiempo_horas":("Extracto;0 h;24 h;48 h;72 h\nAjo;0;12;18;20\nNeem;0;9;14;15\nControl;0;1;2;2",12,["extracto","hora"],None),
    "muestra_replica_texto":("Aislado;Réplica 1;Réplica 2;Réplica 3\nA1;positivo;positivo;negativo\nA2;negativo;negativo;negativo\nA3;positivo;negativo;positivo",9,["aislado"],None),
    "total_columna_fila":("Finca;Vacas;Terneros;Total\nA;10;4;14\nB;12;5;17\nC;8;3;11\nTotal;30;12;42",3,["finca","vacas","terneros"],lambda t:"total" not in t.columns),
    "quinua_localidades":("Variedad;Puno;;Cusco;\n;Rendimiento;Altura;Rendimiento;Altura\nSalcedo;2100;98;2500;110\nPasankalla;1900;95;2300;104\nNegra;1700;90;2200;101",6,["variedad","rendimiento","altura"],None),
    "broca_mes":("Finca;Ene-24;Feb-24;Mar-24\nA;5;6;8\nB;3;4;6\nC;7;9;12",9,["finca"],None),
    "larga_con_fecha":("Fecha;Parcela;Variable;Valor\n01/02/2024;1;Temperatura;18\n01/02/2024;1;Humedad;80\n01/02/2024;2;Temperatura;19\n01/02/2024;2;Humedad;78",2,["fecha","parcela","temperatura","humedad"],None),
    "raiz_tallo_doble":("Tratamiento;Peso fresco;;Peso seco;\n;Hoja;Raíz;Hoja;Raíz\nT1;12;8;2.1;1.5\nT2;14;9;2.4;1.7\nT3;13;7;2.2;1.4",6,["tratamiento","peso_fresco","peso_seco"],None),
    "cat_repeticion":("Variedad;R1;R2;R3\nA;resistente;resistente;susceptible\nB;susceptible;susceptible;susceptible\nC;resistente;susceptible;resistente",9,["variedad","repeticion"],None),
    "alimentos_acostada":("Ración;R1;R2;R3\nProteína (%);18;20;22\nFibra (%);8;7;6\nEnergía (kcal);2800;2900;3000",3,["proteina","fibra"],None),
    "anios_texto":("Cultivo;Año 1;Año 2;Año 3\nAlfalfa;12;15;14\nAvena;8;9;7\nCebada;6;7;8",9,["cultivo"],None),
    "bandeja_celda":("Bandeja;Especie;Germinadas;Total sembradas\n1;Tomate;45;50\n2;Tomate;47;50\n3;Ají;30;50",3,["bandeja","especie","germinadas","total_sembradas"],None),
    "subtotal_ingles":("Region;Farm;Yield\nNorth;F1;5\nNorth;F2;6\nNorth Total;;11\nSouth;F3;4\nSouth;F4;7\nSouth Total;;11\nGrand Total;;22",4,["region","farm","yield"],None),
    "titulo_dos_niveles":("Ensayo 1;;;\nLocalidad: Jauja;;;\n;;;\nTratamiento;R1;R2;R3\nT1;5;6;5\nT2;7;8;7",6,["tratamiento","repeticion"],None),
    "momento_antes_despues":("Parcela;pH antes;pH después;MO antes;MO después\n1;5.1;5.8;2.1;2.6\n2;5.3;6.0;2.4;2.9\n3;5.0;5.7;2.0;2.5",6,["parcela","ph","mo"],None),
    "dosis_n":("Variedad;N0;N60;N120\nA;3.1;4.5;5.2\nB;2.9;4.2;5.0\nC;3.4;4.8;5.6",9,["variedad"],None),
    "lluvia_diaria":("Día;Enero;Febrero;Marzo\n1;5;0;12\n2;0;3;8\n3;10;0;0",9,["dia","mes"],None),
    "muestras_texto_num":("Código;Resultado\nM-001;12.1\nM-002;<0.5\nM-003;14.2\nM-004;13.0",4,["codigo","resultado"],None),
    "rango_edad":("Comunidad;18-30;31-45;46-60\nA;10;20;15\nB;12;18;11\nC;8;25;19",9,["comunidad"],None),
    "productos_dosis_dds":("Producto;Dosis;7 dda;14 dda;21 dda\nSpinosad;0.5;80;85;70\nSpinosad;1.0;90;92;81\nTestigo;0;0;2;5",9,["producto","dosis","dda"],None),
    "encabezado_partido":("Trata-;Peso;Largo\nmiento;(g);(cm)\nT1;12;30\nT2;14;31\nT3;13;29",3,[],lambda t:len(t.columns)==3),
    "altura_lecturas":("Planta;Lectura 1;Lectura 2;Lectura 3;Promedio\n1;30;31;30;30.3\n2;28;29;28;28.3\n3;33;32;33;32.7",9,["planta","lectura"],None),
    "columnas_vacias":("Lote;;Peso;;Color\nA;;12;;rojo\nB;;13;;verde\nC;;11;;rojo",3,["lote","peso","color"],None),
    "si_no_mes":("Productor;Enero;Febrero;Marzo\nAna;sí;no;sí\nLuis;no;no;sí\nRosa;sí;sí;no",9,["productor","mes"],None),
    "macho_hembra":("Granja;Machos;Hembras\nA;120;130\nB;90;95\nC;100;98",3,["granja"],None),
    "parcela_bloque_var":("Bloque;Parcela;Variedad;Peso 1;Peso 2;Peso 3\n1;101;A;12;13;12\n1;102;B;14;15;14\n2;201;B;13;14;15\n2;202;A;11;12;12",12,["bloque","parcela","variedad"],None),
    "tres_encabezados":("Datos de campo;;;;\nTratamiento;Altura;;Hojas;\n;R1;R2;R1;R2\nT1;30;31;8;9\nT2;33;34;10;11",4,["tratamiento","repeticion","altura","hojas"],None),
    "diametro_eje":("Fruto;Diámetro ecuatorial;Diámetro polar;Peso\n1;60;65;120\n2;58;63;115\n3;62;66;125",3,["fruto","diametro_ecuatorial","diametro_polar"],None),
    "suma_final_col":("Trampa;Lunes;Martes;Miércoles;Suma\n1;5;3;4;12\n2;2;6;1;9\n3;7;2;2;11",9,["trampa","dia"],None),
    "plaga_escala":("Planta;Grado 7 días;Grado 14 días\n1;0;2\n2;1;3\n3;0;1",6,["planta","grado"],None),
    "nombre_repetido":("Zona;Productor;Área\nNorte;Ana;2\nNorte;Luis;3\nCentro;Ana;1\nCentro;Rosa;4",4,["zona","productor","area"],None),
    "corte_lote_total":("Lote;Corte 1;Corte 2;Corte 3;Total\nA;10;12;9;31\nB;11;13;10;34\nPromedio;10.5;12.5;9.5;32.5",6,["lote","corte"],None),
    "guion_vacio":("Muestra;Fe;Zn;Cu\nM1;12;—;3\nM2;14;5;—\nM3;—;6;4",3,["muestra","fe","zn"],lambda t:t.isna().sum().sum()==3),
    "temperatura_tratamiento":("Semilla;15 °C;20 °C;25 °C;30 °C\nTara;20;45;70;50\nMolle;15;40;66;48",8,["semilla"],None),
    "cebolla_calibres":("Variedad;Bloque;Primera;Segunda;Tercera;Total\nRoja;1;20;10;5;35\nRoja;2;22;9;6;37\nBlanca;1;18;12;4;34\nBlanca;2;19;11;5;35",4,["variedad","bloque"],lambda t:"total" not in t.columns),
    "fenologia":("Cultivar;Emergencia (dds);Floración (dds);Madurez (dds)\nA;7;60;120\nB;8;65;130\nC;6;58;118",3,["cultivar"],None),
    "muestreo_plaga_doble":("Lote;Muestreo 1;;Muestreo 2;\n;Huevos;Larvas;Huevos;Larvas\nL1;5;2;8;4\nL2;3;1;6;3\nL3;7;4;9;6",6,["lote","muestreo","huevos","larvas"],None),
    "camaras_temp":("Cámara;Día;Temp;Humedad\n1;1;20;80\n;2;21;79\n;3;20;81\n2;1;25;60\n;2;26;61\n;3;25;62",6,["dia","temp","humedad"],lambda t:t.iloc[:,0].notna().all()),
    "peces_estanque":("Estanque;Peso enero;Peso febrero;Peso marzo\nE1;50;80;120\nE2;48;78;115\nE3;52;85;125",9,["estanque","mes"],None),
    "suelo_larga":("Punto;Análisis;Resultado\nP1;pH;5.5\nP1;Materia orgánica;3.2\nP2;pH;6.0\nP2;Materia orgánica;2.8",2,["punto","ph","materia_organica"],None),
    "vivero_mortalidad":("Especie;Vivas;Muertas;% mortalidad\nCedro;90;10;10\nCaoba;85;15;15\nTornillo;95;5;5",3,["especie","vivas","muertas"],None),
    "olivo_ramas":("Árbol;Rama 1;Rama 2;Rama 3;Rama 4\n1;12;14;11;13\n2;15;13;14;16",8,["arbol","rama"],None),
    "titulo_columna_fecha":("Fecha de muestreo: 12/04/2024;;\nParcela;Incidencia;Severidad\n1;20;5\n2;25;8\n3;15;3",3,["parcela","incidencia","severidad"],None),
    "ganado_sexo_anio":("Raza;2022;;2023;\n;Machos;Hembras;Machos;Hembras\nHolstein;10;20;12;22\nJersey;5;15;6;18\nBrown;8;12;9;14",6,["raza","anio"],None),
    "cafe_catacion_juez":("Muestra;Aroma;;Sabor;\n;Juez 1;Juez 2;Juez 1;Juez 2\nM1;8;7.5;8;8\nM2;7;7.5;7;7.5\nM3;8.5;8;8;8.5",6,["muestra","juez","aroma","sabor"],None),
    "forraje_total_mes":("Mes;Alfalfa;Avena;Total\nEnero;100;50;150\nFebrero;110;55;165\nMarzo;90;45;135\nTotal;300;150;450",3,["mes","alfalfa","avena"],lambda t:"total" not in t.columns),
    "evaluacion_visual":("Planta;Evaluador A;Evaluador B\n1;bueno;bueno\n2;regular;malo\n3;malo;malo\n4;bueno;regular",4,["planta"],None),
    "rendimiento_rango":("Localidad;Variedad;Rendimiento;Observación\nJauja;A;12.5;\nJauja;B;13.1;acame\nHuancayo;A;11.0;\nHuancayo;B;12.2;granizo",4,["localidad","variedad","rendimiento"],None),
    "riego_lamina":("Tratamiento;50%;75%;100%\nTomate;30;45;60\nPimiento;20;32;41\nPepino;50;70;85",9,["tratamiento"],None),
    "abejas_visitas":("Flor;8:00;10:00;12:00\nA;5;12;7\nB;3;9;6\nC;4;10;5",9,["flor"],None),
    "subtitulo_categoria":("Pregunta;Sí;No\nMANEJO;;\nUsa abono;20;10\nUsa riego;15;15\nVENTA;;\nVende en feria;25;5\nVende a acopiador;12;18",4,["pregunta"],None),
    "semilla_lote_rep":("Lote;Germinación R1;Germinación R2;Germinación R3\nA;90;92;91\nB;85;84;86",6,["lote"],None),
    "varianza_pie":("Parcela;Altura;Peso\n1;30;12\n2;32;13\n3;31;11\n4;33;14\nMedia;31.5;12.5\nDesv. est.;1.29;1.29",4,["parcela","altura","peso"],None),
    "injerto_dias":("Patrón;Copa;Prendimiento 15 ddi;Prendimiento 30 ddi\nFranco;Hass;90;85\nFranco;Fuerte;88;80\nDuke;Hass;95;93",6,["patron","copa","prendimiento"],None),
    "bromatologico":("Muestra;Humedad;Proteína;Grasa\n;%;%;%\nM1;12;8;3\nM2;11;9;4\nM3;13;8.5;3.5",3,["muestra"],None),
    "trat_descripcion":("Código;Descripción\nT1;Testigo sin abono\nT2;Urea 100 kg\nT3;Guano 5 t",3,["codigo","descripcion"],None),
    "acuaponia_semana":("Semana;Tanque 1;Tanque 2;Tanque 3\n1;7.1;7.0;7.2\n2;7.0;6.9;7.1\n3;6.8;6.9;7.0",9,["semana","tanque"],None),
    "anio_campana":("Campaña;Cultivo;Área;Producción\n2020-2021;Papa;10;200\n;Maíz;5;30\n2021-2022;Papa;12;250\n;Maíz;6;33",4,["campana","cultivo"],lambda t:t.iloc[:,0].notna().all()),
    "nota_lateral":("Planta;Altura;Hojas;;\n1;30;8;;revisar cinta\n2;31;9;;\n3;29;7;;\n4;33;9;;",4,["planta","altura","hojas"],None),
    "tres_factores":("Riego;Abono;Variedad;R1;R2\nGoteo;Urea;A;5;6\n;;B;6;7\n;Guano;A;4;5\n;;B;5;5\nSurco;Urea;A;3;4\n;;B;4;4",12,["riego","abono","variedad"],lambda t:t["riego"].notna().all() and t["abono"].notna().all()),
    "unidades_mezcla":("Predio;Superficie\nA;2.5 ha\nB;1.0 ha\nC;3.2 ha",3,["predio"],lambda t:abs(t.iloc[:,1].sum()-6.7)<.01),
    "meses_en_filas_anios":("Año;Mes;Lluvia\n2022;Enero;120\n;Febrero;100\n2023;Enero;130\n;Febrero;90",4,["mes","lluvia"],lambda t:t.iloc[:,0].notna().all()),
    "doble_medida_semana":("Dieta;Peso S1;Peso S2;Consumo S1;Consumo S2\nA;300;340;50;55\nB;310;345;52;58\nC;295;330;49;53",6,["dieta","peso","consumo"],None),
    "productor_lista":("N°;Productor;Cultivos\n1;Ana;papa, maíz\n2;Luis;maíz\n3;Rosa;papa, haba",3,["productor","cultivos"],None),
}


def prueba(nombre, ia):
    """(¿sale bien?, tablas)"""
    hoja, filas, columnas, extra = HOJAS[nombre]
    f = acomodar([[v or None for v in x.split(";")] for x in hoja.split("\n")])
    tablas = motor.ordenar(motor.analizar(f.g, ia, f.una)[0])[0]
    t = tablas[0] if len(tablas) == 1 else None
    return t is not None and len(t) == filas and set(columnas) <= set(t.columns) and (extra is None or bool(extra(t))), tablas


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from allichay.ia import Clasificador
    ia, bien = Clasificador("sin_correcciones"), 0
    elegidas = [n for n in HOJAS if len(sys.argv) < 2 or n in sys.argv[1:]]
    for n in elegidas:
        ok, tablas = prueba(n, ia)
        bien += ok
        if not ok:
            print("-", n, [(len(t), list(t.columns)) for t in tablas])
    print(f"{bien} de {len(elegidas)} hojas bien")
