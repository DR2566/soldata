from invenio_assets.webpack import WebpackThemeBundle

theme = WebpackThemeBundle(
    __name__,
    ".",
    default="semantic-ui",
    themes={
        "semantic-ui": dict(
            entry={
                "solset_search": "./js/solset/search/index.js",
                "solset_deposit_form": "./js/solset/forms/index.js",
                "solset_record_detail": "./js/solset/record_detail/index.js",
            },
            dependencies={},
            devDependencies={},
            aliases={
                "@js/solset": "./js/solset"
            },
        )
    },
)
