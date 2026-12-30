Quick start
-----------

Install
~~~~~~~

To install lite version (``AcrylicLabel`` is not available) use pip:

.. code:: shell

   pip install PySide6-Fluent-Kit==2.0.1 -i https://pypi.org/simple/

Or install full-featured version use pip:

.. code:: shell

   pip install "PySide6-Fluent-Kit[full]==2.0.1" -i https://pypi.org/simple/

.. note:: Starting from clean release ``2.0.1`` (paired with ``PySide6-Frameless-Kit==1.0.1``), import names are ``fluentkit`` and ``framelesskit`` with no legacy shim, so this package can coexist safely with upstream ``PySide6-Fluent-Widgets`` (``qfluentwidgets``). If you previously installed the polluted first release ``2.0.0`` / ``1.0.0``, uninstall both packages first and install ``2.0.1`` + ``1.0.1``.

Run example
~~~~~~~~~~~

After installing PySide6-Fluent-Kit package using pip, you can run any
demo in the examples directory, for example:

.. code:: python

   cd examples/gallery
   python demo.py

.. note:: If you encounter ``ImportError: cannot import name 'XXX' from 'fluentkit'``, it indicates that the package version you installed is too low. You can replace the mirror source with https://pypi.org/simple and reinstall again.
