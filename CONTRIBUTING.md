# Contributing to Orca

## Asking Questions and Filing Issues

[Issues](https://gitlab.gnome.org/GNOME/orca/-/work_items) should NOT be filed for
support questions. If you need help or have questions about Orca, the
[Orca mailing list](https://www.freelists.org/list/orca) is a great place to ask.
Members of the community sometimes also report bugs or request features on the list.

Please do NOT file bug reports in GitLab in the following circumstances:

* The bug is a non-critical bug in a version of Orca that is no longer supported.
  The default issue template states the cut-off point. If you are unable to run a
  supported version yourself, please report the bug in the issue tracker of the
  downstream provider of the version you are using.
* The bug only occurs in a forked or otherwise modified version of Orca. If you are
  unable to run an unmodified upstream or distro-provided version of Orca yourself,
  please report the bug to the provider of that fork/modification.
* The bug only occurs when using a User Extension. If disabling User Extensions
  fixes the bug, please report the bug to the provider of the extension which causes
  the bug.

When reporting an issue on the list or in GitLab, please provide the following:

* Version details:
   * Output of `orca -v`
   * For bugs, and if known, the version or commit of Orca where the bug is not present
* Concrete and concise steps to reproduce the bug
* Concrete and concise expected and actual results
* If appropriate, a test page, document, or other reproducer
* If appropriate, [a debug log](https://orca.gnome.org/debugging.html) captured showing
  the problem

These details make it much easier for maintainers to understand and reproduce the
issue you are reporting.

When reporting an issue on the list or in GitLab, please refrain from providing the
following:

* A wall of text. The developers working on your issue will likely ignore it, and
  may miss a key piece of information as a result.
* Claims that you have not fact-checked yourself. Information that seems plausible
  but is inaccurate is at best a distraction that takes developer time that could
  have instead been spent addressing your issue.
* Detailed analysis. The developers working on your issue will perform their own
  analysis regardless of whether you provide one or not. (Concise, accurate notes
  are fine.)

## Writing a User Extension

Orca v51 and later support User Extensions. User Extensions make it possible for you
to develop and maintain features and share them with others. This is a great way to
add functionality that may not fit within the scope of Orca and/or cannot be accepted
into Orca, e.g. because it does not work in Wayland. For more information on writing
User Extensions see [docs/user-extensions.md](docs/user-extensions.md).

## Submitting Merge Requests

For non-trivial bug fixes and feature contributions, please file an issue first, as
described above. This helps the maintainers better understand your proposed change.
Merge requests for non-trivial changes that are submitted without an issue may be
ignored or closed by the maintainers.

Please keep in mind that while Orca is a screen reader for all desktop environments,
it is part of the GNOME project. As such, merge requests for new features that do not
work in Wayland will not be accepted. Consider writing a User Extension instead.

Merge requests to add workarounds for bugs in other applications or toolkits will
likely not be accepted. Working around such bugs was done in the past, and it made
Orca more fragile and less performant. Since then, many of these workarounds were
removed and there are plans to remove those that remain. Adding new workarounds,
or making changes that prevent the removal of those which still exist, would be a
step in the wrong direction.

Be prepared to explain your changes yourself. Do not submit changes that you do not
fully understand. If you cannot be certain that your contribution complies with Orca's
license (LGPL 2.1 or later), it should not be submitted.

Smaller changes are highly preferred. The bigger the change, the longer it will take
the maintainers to review it.

Prefer self-documenting code over code comments. When code comments are needed, they
should be clear and concise.

Provide integration tests wherever possible. Integration tests provide coverage for
actual Orca usage with applications and are much more likely to catch regressions than
a heavily-mocked unit test. Your integration test(s) should fail without your change
and pass with it. If you are able to provide an integration test that covers your change,
there is no need to also provide a unit test.

Note that Orca's integration test suite is still growing. If adding integration test
coverage cannot be done due to the current lack of the necessary app needed to reproduce
the bug, please check with the maintainers regarding how to proceed. See
[tests/README.md](tests/README.md) for the current state and documentation related to
Orca's tests.

Be sure that the issue you are addressing is still reproducible in Orca's main branch.
If you have identified a bug in an earlier version of Orca and have a proposed fix
based on that version, there is a possibility that the issue has since been addressed
through a different solution. The fact that the code you propose to modify is still
present in the main branch does not prove the issue you're trying to fix is still
present. An integration test which performs the steps to reproduce the bug, asserts
the expected speech and braille, and fails because the expected speech and/or braille
did not result, makes it easy to see that the bug is still present. But if writing an
integration test was not possible, you must manually verify that your change is still
needed by reproducing the bug yourself while running Orca from the main branch.

Orca provides pre-commit hooks for formatting, linting, spelling, project-specific
rules, and type checking. Most distros provide a `pre-commit` package. Otherwise you
can install it via `pip`. Run `pre-commit install` after installing the package.
The hooks run automatically when you commit, and some modify files. If the pre-commit
hooks prevent your commit from succeeding, read the output, address any failures that
the hooks didn't address automatically, and retry the commit.

Merge requests should be submitted as drafts unless and until they are ready for
maintainer review. Please do not mark a merge request as ready for review until you
have reviewed and tested your changes, completed the applicable checks described above,
and are prepared to address technical questions about your implementation. A change
appearing to work as intended does not necessarily mean it is ready for review.

When writing the overview, please follow the guidelines described above regarding
what NOT to provide when reporting an issue.

Commit messages should be in the following format:

```
Title of the commit

Explanation of the commit. This should be concise, but provide enough
details for the maintainers reviewing your change. Any other information
should be contained in the issue you filed for the change.

XXX issue #1234 (where XXX is "Closes" or "See")
```

## AI Contribution Policy

Orca is a project by humans for humans. We prefer contributions that
are produced by human creativity, we expect a human to take full
responsibility for each contribution, and we will take more joy in
reviewing contributions when there's people at the other end of the
line to stand by their changes.

An LLM/GenAI-generated patch costs you very little time. It costs the
maintainers much more time, both during the review process and in the
years that follow, should your patch be accepted.

If you use LLM/GenAI tools for your contributions, here are the rules
you must follow, in addition to those stated in the sections above:

### Requirements

1. Use AI as a tool. Verify behavior, correctness, and compatibility
   yourself prior to submitting your contribution. Do not ask the
   maintainers to do this for you.
1. Keep changes narrow and limited. Do **NOT** use LLM/GenAI tools to
   generate broad rewrites, large refactorings, or style changes.
1. Do **NOT** submit generated code, documentation, or tests that you
   don't understand.
1. Do **NOT** fabricate benchmarks, bug reports, test results, code
   samples, or reproducers.
1. Do **NOT** include private code, credentials, tokens, or any other
   confidential material.
1. Respect the licensing and attribution requirements.

### Disclosure

Always disclose the use of LLM/GenAI tools when creating an issue or
a merge request. When creating a merge request, your disclosure should
include the following:

1. The extent to which the LLM/GenAI tools were used.
1. The extent to which you understand and can explain what your changes do
   and how they interact with the rest of Orca without the use of LLM/GenAI
   coding tools.
1. Whether or not you would be able to debug the code you are providing and
   implement any suggested changes without the use of LLM/GenAI.

Do not include trailers like "Co-authored-by:" or "Assisted-by:" in
commit messages, since they serve as free advertising for AI companies.

### Reviews

1. Describe your changes, and the verification steps.
1. Be prepared to explain all the changes yourself.
1. Do **NOT** feed the review feedback to an LLM/GenAI tool.

### Maintainers expectations

1. Review LLM/GenAI-assisted contributions more strictly than any other contribution.
1. Require reproducibility in fixes and tests.
1. Reject changes that appear to be unverified LLM/GenAI output.
1. Reject comments and feedback that appear to be LLM/GenAI output.

> A COMPUTER CAN NEVER BE HELD ACCOUNTABLE.
> THEREFORE A COMPUTER MUST NEVER MAKE A MAINTENANCE DECISION.
