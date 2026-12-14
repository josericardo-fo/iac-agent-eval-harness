"""Roda um check.py do CloudOpsBench com o shim do checkkit (dentro da toolchain).

Uso: `python3 -I run_check.py <dir do shim> <check.py>`. Saída: exit 0 = PASS, 1 = falha de
verificação, 2 = erro (mesma convenção do levantamento). A última linha do stdout é
`CHECK_RESULT {json}` com o código, as checagens registradas e as falhas.
"""

import json
import runpy
import sys
import traceback

RESULT_MARKER = "CHECK_RESULT "


def exit_code(code) -> tuple[int, str | None]:
    """`SystemExit.code` -> (código, mensagem de erro). Só 0/1 valem; o resto é erro (2)."""
    if code is None or code == 0:
        return 0, None
    if isinstance(code, int):
        return (code, None) if code == 1 else (2, f"exit code {code}")
    return 2, str(code)[:1500]


def main() -> int:
    sys.path.insert(0, sys.argv[1])
    import checkkit

    rc = 0
    error = None
    try:
        runpy.run_path(sys.argv[2], run_name="__main__")
    except (checkkit.VerificationFailure, AssertionError) as exc:
        print("VERIFICATION_FAILURE:", str(exc)[:1500])
        rc = 1
    except SystemExit as exc:
        rc, error = exit_code(exc.code)
        if error:
            print("SYSTEM_EXIT:", error)
    except BaseException:
        traceback.print_exc()
        rc = 2
    result = {
        "returncode": rc,
        "checks": checkkit.results,
        "failures": checkkit.failures,
        "ok_message": checkkit.ok_message,
    }
    if error:
        result["error"] = error
    sys.stderr.flush()
    print(RESULT_MARKER + json.dumps(result), flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
