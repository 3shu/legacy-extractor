// Generado por legacy-extractor (generar --destino react) desde plan/SINT_GEN.json. NO EDITAR.
import type { Definicion } from '@/generado/tipos'

// Origen: FORMULARIO:SINT_GEN. Título: el de la ventana; etiquetas: Prompt de cada ítem, tal cual.
export const definicion: Definicion = {
  "formulario": "SINT_GEN",
  "titulo": "Clientes y pólizas",
  "parametros": [],
  "bloques": [
    {
      "bloque": "B01",
      "ruta": "/api/mod-sint-gen/sint-gen/b01",
      "operaciones": {
        "insertar": true,
        "actualizar": true,
        "borrar": true
      },
      "filtros": [],
      "campos": [
        {
          "clave": "codcli",
          "item": "B01.CODCLI",
          "etiqueta": "Código",
          "tipoDato": "Number",
          "longitud": 8,
          "obligatorio": true,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": null,
          "copiaDe": null
        },
        {
          "clave": "nombre",
          "item": "B01.NOMBRE",
          "etiqueta": "Nombre",
          "tipoDato": "Char",
          "longitud": 40,
          "obligatorio": false,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": null,
          "copiaDe": null
        }
      ],
      "lovs": {},
      "botones": []
    },
    {
      "bloque": "B02",
      "ruta": "/api/mod-sint-gen/sint-gen/b02",
      "operaciones": {
        "insertar": true,
        "actualizar": true,
        "borrar": true
      },
      "filtros": [
        {
          "param": "b01_codcli",
          "fuente": "bloque",
          "bloque": "B01",
          "clave": "codcli"
        }
      ],
      "campos": [
        {
          "clave": "codcli",
          "item": "B02.CODCLI",
          "etiqueta": "CODCLI",
          "tipoDato": "Number",
          "longitud": 8,
          "obligatorio": false,
          "visible": false,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": null,
          "copiaDe": {
            "bloque": "B01",
            "clave": "codcli"
          }
        },
        {
          "clave": "numpol",
          "item": "B02.NUMPOL",
          "etiqueta": "Póliza",
          "tipoDato": "Char",
          "longitud": 12,
          "obligatorio": true,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": "LV_RAMOS",
          "copiaDe": null
        },
        {
          "clave": "estado",
          "item": "B02.ESTADO",
          "etiqueta": "Estado",
          "tipoDato": "Char",
          "longitud": 1,
          "obligatorio": false,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [
            {
              "etiqueta": "Activa",
              "valor": "A"
            },
            {
              "etiqueta": "Anulada",
              "valor": "N"
            }
          ],
          "lov": null,
          "copiaDe": null
        },
        {
          "clave": "descramo",
          "item": "B02.DESCRAMO",
          "etiqueta": "Ramo",
          "tipoDato": "Char",
          "longitud": 40,
          "obligatorio": false,
          "visible": true,
          "soloLectura": true,
          "bd": false,
          "lista": [],
          "lov": null,
          "copiaDe": null
        }
      ],
      "lovs": {
        "LV_RAMOS": {
          "ruta": "/api/mod-sint-gen/sint-gen/lov/lv-ramos",
          "retorno": {
            "CODRAMO": "numpol",
            "DESCRIP": "descramo"
          },
          "binds": []
        }
      },
      "botones": [
        {
          "item": "B02.ANULAR",
          "etiqueta": "Anular"
        }
      ]
    }
  ]
}
