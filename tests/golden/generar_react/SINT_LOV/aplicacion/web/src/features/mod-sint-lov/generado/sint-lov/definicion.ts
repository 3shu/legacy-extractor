// Generado por legacy-extractor (generar --destino react) desde plan/SINT_LOV.json. NO EDITAR.
import type { Definicion } from '@/generado/tipos'

// Origen: FORMULARIO:SINT_LOV. Título: el de la ventana; etiquetas: Prompt de cada ítem, tal cual.
export const definicion: Definicion = {
  "formulario": "SINT_LOV",
  "titulo": "Pólizas por producto",
  "parametros": [
    {
      "param": "b01_codpol",
      "etiqueta": "CODPOL",
      "tipoDato": "Char",
      "longitud": 4,
      "lov": {
        "ruta": "/api/mod-sint-lov/sint-lov/lov/lv-prod",
        "retorno": {
          "CODPROD": "b01_codpol"
        },
        "binds": []
      }
    },
    {
      "param": "b01_numpol",
      "etiqueta": "NUMPOL",
      "tipoDato": "Number",
      "longitud": 10,
      "lov": {
        "ruta": "/api/mod-sint-lov/sint-lov/lov/lv-pol",
        "retorno": {
          "NUMPOL": "b01_numpol"
        },
        "binds": [
          {
            "param": "b01_codpol",
            "fuente": "pantalla",
            "bloque": "B01",
            "clave": "codpol"
          }
        ]
      }
    }
  ],
  "bloques": [
    {
      "bloque": "B02",
      "ruta": "/api/mod-sint-lov/sint-lov/b02",
      "operaciones": {
        "insertar": true,
        "actualizar": true,
        "borrar": true
      },
      "filtros": [
        {
          "param": "b01_codpol",
          "fuente": "pantalla",
          "bloque": "B01",
          "clave": "codpol"
        },
        {
          "param": "b01_numpol",
          "fuente": "pantalla",
          "bloque": "B01",
          "clave": "numpol"
        }
      ],
      "campos": [
        {
          "clave": "codpol",
          "item": "B02.CODPOL",
          "etiqueta": "Producto",
          "tipoDato": "Char",
          "longitud": 4,
          "obligatorio": false,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": null,
          "copiaDe": null
        },
        {
          "clave": "numpol",
          "item": "B02.NUMPOL",
          "etiqueta": "Póliza",
          "tipoDato": "Number",
          "longitud": 10,
          "obligatorio": false,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": null,
          "copiaDe": null
        },
        {
          "clave": "codplan",
          "item": "B02.CODPLAN",
          "etiqueta": "Plan",
          "tipoDato": "Char",
          "longitud": 3,
          "obligatorio": false,
          "visible": true,
          "soloLectura": false,
          "bd": true,
          "lista": [],
          "lov": "LV_PLAN",
          "copiaDe": null
        }
      ],
      "lovs": {
        "LV_PLAN": {
          "ruta": "/api/mod-sint-lov/sint-lov/lov/lv-plan",
          "retorno": {
            "CODPLAN": "codplan"
          },
          "binds": [
            {
              "param": "b02_codpol",
              "fuente": "registro",
              "bloque": "B02",
              "clave": "codpol"
            }
          ]
        }
      },
      "botones": []
    }
  ]
}
