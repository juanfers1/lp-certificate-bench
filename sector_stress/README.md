# Límite sectorial y estrés de construcción

Piloto sintético para discutir apetito de riesgo. Todos los montos están en millones de pesos colombianos. Se invierten 100.000 en 11 tramos de 8 sectores durante un año. Cada tramo tiene un cupo, un cupón contractual, una probabilidad de incumplimiento (PD) y una severidad en caso de incumplimiento (LGD). El fondeo cuesta 8 % anual. Los supuestos son ilustrativos y todas las exposiciones son ficticias. [Datos de entrada](tramos.csv)

## Diseño

Para cada tope entre 0 % y 100 %, en pasos de un punto porcentual, HiGHS símplex dual elige las posiciones que maximizan el margen base anual. Cada peso de exposición aporta su cupón menos el fondeo y la pérdida esperada base (PD × LGD). El presupuesto se invierte por completo, la posición puede variar entre cero y el cupo de cada tramo, y la suma de las posiciones en construcción respeta el tope. Los demás insumos se mantienen fijos.

Después de optimizar se aplica el mismo deterioro sectorial a cada cartera, sin reasignar posiciones. En construcción se duplica la PD y se suman 10 puntos porcentuales a la LGD, ambas acotadas al 100 %. Los demás sectores conservan sus parámetros. La pérdida bajo estrés es la suma de exposición × PD estresada × LGD estresada. Mide pérdida crediticia total condicionada al escenario. No se ha asignado una probabilidad de ocurrencia al choque. El modelo asume exposición constante y excluye impuestos, gastos operativos, costo de capital y contagio entre sectores.

## Resultados anuales

| Tope de construcción | Exposición en construcción | Margen base | Pérdida base | Pérdida bajo estrés |
| ---: | ---: | ---: | ---: | ---: |
| 100 % | 37.000 | 5.795 | 1.214 | 2.180 |
| 37 % | 37.000 | 5.795 | 1.214 | 2.180 |
| 36 % | 36.000 | 5.794 | 1.196 | 2.120 |
| 30 % | 30.000 | 5.784 | 1.080 | 1.752 |
| 20 % | 20.000 | 5.740 | 940 | 1.276 |

El óptimo sin tope efectivo ocupa 37.000 en construcción. Al 37 % la exposición coincide con el tope. Cualquier tope inferior obliga a mover posiciones porque los márgenes unitarios son distintos y la cartera óptima sin restricción sectorial es única. Por encima del 37 % la restricción queda holgada.

Del 37 % al 30 %, construcción C pasa de 11.000 a 4.000. Tecnología absorbe 3.000 y logística 4.000. El margen base cae 11 y la pérdida total bajo estrés cae 428. De esa última diferencia, 134 ya corresponden a menor pérdida base. El incremento de pérdida atribuible al choque baja de 966 a 672, una diferencia de 294. Esto evita contar la pérdida base dos veces al interpretar el margen.

Del 30 % al 20 %, el margen cae otros 44 y la pérdida total bajo estrés cae otros 476. Los tramos que es necesario sustituir cambian a medida que se reduce el tope. La pérdida estresada y el margen anteriores dependen de los supuestos elegidos. Para aplicar la comparación a apetito, el equipo debe fijar una tolerancia de pérdida y calibrar los parámetros de cartera y de estrés. [Los 101 escenarios](resultados.csv)

## Reproducibilidad y certificado

Desde la raíz del repositorio, con SciPy instalado, ejecutar:

```sh
python sector_stress/sector_stress.py --allocations
python sector_stress/sector_stress.py --each-percent
```

La exposición se recupera en millones enteros para estos datos. El código verifica los límites y el presupuesto con aritmética exacta. También verifica la optimalidad del problema continuo. Para precios de presupuesto y de tope sectorial, respectivamente p libre y q ≥ 0, se obtiene una cota superior sumando el presupuesto multiplicado por p, el tope monetario multiplicado por q y, por cada tramo, el cupo multiplicado por el exceso positivo del margen unitario sobre los precios aplicables. El verificador enumera candidatos obtenidos de los márgenes, exige que una de esas cotas coincida exactamente con el margen de la cartera y falla si hay diferencia. Las 101 carteras pasaron esta verificación. El optimizador utilizado en el piloto es HiGHS. [Código](sector_stress.py)
