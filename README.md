# Ban All Code Comments

## Usage

To ban comments in Rust, add the following to your prek.toml

```toml
[[repos]]
repo = "https://github.com/nishaq503/prek-hooks"
rev = "v0.1.0"

[[repos.hooks]]
id = "ban-rust-comments"
args = ["--ban-docs"]
```

