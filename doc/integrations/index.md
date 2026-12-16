# Integrations

::::{if} var.build_config.target == "reports"
```{toctree}
:maxdepth: 2
:glob:

/build/**/reports/test_*_index
```
::::

::::{if} var.build_config.target != "reports"
```{toctree}
:maxdepth: 2
:glob:

/test/**/doc/index
```
::::
