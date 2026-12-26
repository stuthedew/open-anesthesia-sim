---
paths:
  - "/tests/unit/**"
  - "/tests/integration/**"
  - "/tests/reference/**"
---

# Where a simulator test's expected value comes from

A test catches a wrong clinical value only when its expected value was worked
out some other way than by running the code under test. Neither coverage nor a
mutation score shows whether that is so (project owner, 2026-10-17, ratified,
over leaving it as advice in one reply, `PL-3KMD`).

It applies when you write or change a simulator test of a value that a user
could see: a concentration, a MAC fraction, a band, a time, a label or a
message.

1. **Take the expected value from a source independent of the code under
   test.** Any of these will do: a literal transcribed from a paper, with its
   table or page in a comment; a closed-form solution; a calculation the test
   does itself; or a fresh run built directly with the settings the test is
   about. Never read the expected value from the snapshot, state or object
   that the test exercises (`PL-JPS2`).
2. **Check a control that changes a run's state against a fresh run.** An
   agent switch, a reset or a branch is meant to produce a particular state.
   Build that state directly, without the control, and compare the two
   (`PL-QJXS`).
3. **Check a stored clinical value against its source, not only against
   itself.** A literal copied from the data file catches a later change to
   the value, and does not catch a value that was wrong when it was stored. So
   each stored clinical value also needs one test whose expected literal was
   transcribed from the adopted source, with the source's table or page beside
   it (`PL-H1JH`).
4. **Say how large an error a published-data comparison can detect.** Where a
   test claims to validate the model against published data, its docstring
   states the size of error it would catch. The Yasuda comparison passes with
   the fat tissue:gas coefficient doubled or halved, so passing it does not
   show that the fat compartment is right (`PL-9YHR`).
5. **Test a rule about a collection with at least three entries.** With two
   entries, many wrong slices give the same list as the right one:
   `segments[:-1]` and `segments[:1]` are equal (`PL-ZH1F`).
6. **Run a regression test against the code before the fix.** It must fail
   there. Record the command and the failing assertion's message in the
   item. Where the test needs an interface that the fix added, record a
   variant that does not need it (`PL-6JKB`).
7. **Say what kind of limit each chosen tolerance is, and where its number
   comes from**, in a comment beside it. A numerical limit comes from the
   method's expected error or from the rounding of the arithmetic, and the
   comment says which and how large. A clinical or published limit comes from
   a source, and the comment cites it with its table or page. A bare
   `pytest.approx` chooses no value and needs no comment. Write a limit at the
   size of rounding error as a multiple of `math.ulp` of the compared value.
   `tests/conftest.py` refuses a `pytest.approx` or `math.isclose` limit below
   the floating-point spacing, but it cannot see a hand-written
   `abs(a - b) < limit` (`PL-NYFZ`). Before you add a second limit on a value
   that a test already bounds, check whether the two overlap, because the
   looser one can then never fail (`PL-VXM0`).

A high mutation score does not replace any of this. mutmut never changes the
data files or module-level constants, and a mutant cannot show whether an
expected value is right. `docs/mutation-testing.md` holds the mutation recipe
and its baselines.
