# Redaction

Read by `report-bug` before it writes any text that leaves the machine.
The issue goes to a public repository.

These rules cover the title, the body, a comment, and search keywords.
The Bug template says to quote error text exactly. When that conflicts with these rules, these rules win.

## Replace

| Data | Replace with |
|---|---|
| Absolute path, also one that holds the plugin's files | `<path>`, or for a plugin file its path from the plugin root |
| Project name, repository name, package name | `<project>` |
| Ticket key or ticket link | `<ticket>` |
| Project code: source lines, file, class, function, branch, and commit names | `<code>` |
| Email address | `<email>` |
| Person's name or user name | `<name>` |
| Internal URL, host name, or IP address | `<internal-url>` |
| Secret: password, token, key, or cookie | `<secret>` |

When you cannot tell whether a word belongs to the user's project, replace it.

In the body and in a comment, put every label inside a code span or a code block.
Outside one, GitHub drops `<project>` as an unknown HTML tag, and `<code>` breaks the text after it.
The title is plain text, so write its labels without backticks.

## Keep

- Names of the plugin's skills, agents, and hooks, and their paths from the plugin root.
- The public URL of the plugin, `https://github.com/hungnb94/claude-workflow`.
- Version numbers of the plugin, Claude Code, and the operating system.
- Error text, with every item from the table above replaced inside it.

## Read it a second time

After you write the files, read each one back.
Check it against one row of the table at a time, over the whole text.
When you replace something, read the file again.
