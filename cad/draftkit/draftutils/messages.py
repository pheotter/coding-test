"""Message helpers.

In FreeCAD these route to the Report view. Here they collect into a list so a
test can assert that a migration announced itself.
"""

LOG = []


def _msg(text, end="\n"):
    LOG.append(("msg", str(text)))


def _log(text, end="\n"):
    LOG.append(("log", str(text)))


def _wrn(text, end="\n"):
    LOG.append(("wrn", str(text)))


def _err(text, end="\n"):
    LOG.append(("err", str(text)))


def clear():
    LOG.clear()
