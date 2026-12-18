# Blacklist Analysis Notes

For Android package blacklist questions, verify both the package declaration and the enforcement path.

Primary enforcement signals:

- `disableBlacklistedPackages()`
- `getBlacklistedApps()`
- `COMMON_BLACKLISTED_APPS`
- `mBlacklistedApps`
- `disablePackage(packageName, true)`
- Knox `ApplicationPolicy.setDisableApplication(...)`
- Android `PackageManager.setApplicationEnabledSetting(...)`

Interpretation rules:

- A package is "blacklisted in Config" when it appears in a device profile list returned by `getBlacklistedApps()` or a common list used by that profile.
- A package is "blacklisted in Monitor" only if Monitor declares or applies its own blacklist list. A Monitor AIDL client method that calls Config is delegation, not an independent Monitor blacklist.
- If a package exists only in comments, tests, manifest permissions, or unrelated strings, call it a string hit, not a blacklist entry.
