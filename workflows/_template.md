# Workflow: <name>

Status: Template only; fill in all placeholders before execution.

## Objective

<Describe the user's goal and what is outside the task.>

## Required inputs

- <Sources, files, parameters, filters, and limits.>
- <Required service access and environment variable names; never include secrets.>

## Tools

- <Existing tools to reuse, or authorized tools to create in tools/.>
- <Exact commands, dependencies, and any external services used.>

## Steps

1. Validate inputs and required access before making external calls.
2. <Execute the tools in the required order with explicit inputs.>
3. <Validate results against the completion criteria.>
4. <Deliver the result to the agreed destination and report its location.>

## Expected outputs

- Deliverable: <format, fields, and cloud destination; record any user-approved local exception.>
- Intermediates: <paths under .tmp/; all must be regenerable.>

## Completion criteria

- <Measurable checks for correctness, completeness, and requested limits.>
- <Stopping condition, including what to report if the target cannot be met.>

## Failure handling and edge cases

- <How to handle missing inputs, empty results, duplicates, and partial results.>
- <Retry limits and behavior for authentication, rate limits, or service failures.>
- Inspect errors, fix the cause, and verify the fix. Follow CLAUDE.md for paid-call retries and workflow changes.
- <How to resume safely without duplicating external writes or completed work.>
- Report unresolved failures and incomplete output clearly; do not claim success.

## Lessons learned

<Record verified constraints, fixes, and dates as the workflow evolves. No secrets.>
