module.exports = {
  root: true,
  extends: ["eslint:recommended"],
  env: {
    node: true,
    es2021: true
  },
  ignorePatterns: ["dist", "build", "node_modules"],
  overrides: [
    {
      files: ["**/*.ts", "**/*.tsx"],
      parser: "@typescript-eslint/parser",
      plugins: ["@typescript-eslint"],
      extends: [
        "plugin:@typescript-eslint/recommended",
        "plugin:react-hooks/recommended"
      ],
      parserOptions: {
        ecmaVersion: "latest",
        sourceType: "module"
      },
      rules: {}
    }
  ]
};
