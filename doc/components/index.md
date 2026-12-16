# Components

::::{if} var.build_config.target == "reports"
```{toctree}
:maxdepth: 2
:glob:

/build/**/reports/components_*_index
```
::::

::::{if} var.build_config.target != "reports"
```{toctree}
:maxdepth: 2
:glob:

/components/**/doc/index
```
::::
