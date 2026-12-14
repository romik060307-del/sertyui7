# DroidBench Lite

A lightweight Windows desktop control panel for the **official Android Emulator**. It lets you create one Android 9 virtual device, start/stop it, install APK files, take screenshots, and export Android `logcat` output. It does not require a physical phone.

> **Important:** the Windows app built by GitHub Actions is `DroidBenchLite.exe`, not an APK. The APK is the Android app you install *inside* the virtual device. The actual Android runtime is provided by Google's Android SDK Emulator; this project does not reimplement Android or pretend to run APKs in a fake browser simulation.

## What is included

- Simple Windows desktop GUI built with Python/Tkinter.
- SDK folder detection and manual SDK path selection.
- One-device setup profile: Android 9 (API 28), x86_64, 1,536 MB virtual RAM, 2 CPU cores, 720×1280 display.
- Start/stop the Android virtual device.
- Install an APK with `adb install -r`.
- Save a PNG screenshot and export the last 1,500 lines of Android logcat.
- GitHub Actions workflow to build a Windows `.exe` automatically.

## Requirements on the PC that will run the emulator

1. Windows 10/11 64-bit.
2. Hardware virtualization enabled in BIOS/UEFI and Windows Hypervisor Platform (WHPX) available.
3. Android SDK Command-line Tools, Android Emulator, and Platform-Tools. Android Studio can also be used to install/manage these SDK packages.
4. Java runtime required by the installed Android command-line tools (use a current supported JDK if `sdkmanager` asks for it).
5. Enough free disk space for the SDK and Android system image.

The desktop control panel itself is small. **The Android virtual device is not zero-RAM:** the profile uses 1.5 GB virtual RAM. Google documents 1,536 MB as the lower end of the emulator's configurable memory range and recommends a PC with 16 GB RAM for the Android Emulator experience. Actual host RAM use varies by Windows, emulator version, graphics driver, and the app being tested. A PC with little RAM may be slow or may fail to boot the emulator.

## Install Android SDK components

Install Android SDK Command-line Tools (latest) from the official Android developer website, or use Android Studio's SDK Manager. The selected SDK root should contain folders such as `cmdline-tools`, `platform-tools`, and `emulator`.

After opening DroidBench Lite:

1. Click **Pilih folder** and select the main Android SDK directory.
2. Click **Siapkan emulator Android 9**. The app uses `sdkmanager` to install `platform-tools`, `emulator`, and `system-images;android-28;default;x86_64`, accepts SDK licenses in the command process, and creates the AVD.
3. Click **Bantuan / cek akselerasi** to check Windows virtualization acceleration.
4. Click **Jalankan emulator** and wait for the Android home screen to finish booting.
5. Click **Pilih & pasang APK** and choose the APK you want to test.

If the AVD setup command reports that the Android 9 x86_64 image is unavailable in a future SDK repository, install a compatible x86_64 system image from SDK Manager and update `SYSTEM_IMAGE` in `main.py` to that exact package ID before rebuilding.

## Build with GitHub Actions

1. Create a new GitHub repository.
2. Upload the contents of this folder to the repository root. Keep the `.github/workflows/build-windows.yml` file in place.
3. Push to the `main` or `master` branch, or open **Actions → Build DroidBench Lite for Windows → Run workflow**.
4. When the workflow finishes, open its run and download the artifact named **DroidBenchLite-Windows**.
5. Extract the artifact and run `DroidBenchLite.exe` on your Windows PC.

The GitHub runner only builds the control-panel EXE. It does not bundle Google's Android system image or the emulator runtime into the EXE, because that would make the download very large and still would not remove the host PC's RAM/virtualization requirements.

## Run from source

```powershell
py -3 main.py
```

## Troubleshooting

- **SDK Manager not found:** make sure `cmdline-tools/latest/bin/sdkmanager.bat` and `avdmanager.bat` exist inside the SDK root you selected.
- **Emulator acceleration unavailable:** enable CPU virtualization in BIOS/UEFI and enable Windows Hypervisor Platform in Windows Features, then restart Windows.
- **Emulator opens but does not boot:** close other virtual machines, check free RAM/disk space, update the Android Emulator package, and inspect the log output.
- **APK install fails:** confirm the file is a valid `.apk`, wait for Android to finish booting, and check whether the APK supports the emulator's Android version and x86_64 ABI. Some APKs contain ARM-only native libraries and may need an ARM-compatible test environment.
- **App runs differently from a real phone:** emulator results do not replace final testing on real hardware, especially camera, sensors, Bluetooth, telephony, push notifications, and manufacturer-specific behavior.

## Official references

- Android Emulator: https://developer.android.com/studio/run/emulator
- Emulator command-line options: https://developer.android.com/studio/run/emulator-commandline
- Android SDK command-line tools: https://developer.android.com/tools
- SDK Manager: https://developer.android.com/tools/sdkmanager
- Hardware acceleration: https://developer.android.com/studio/run/emulator-acceleration

## License

MIT. Android SDK and Android Emulator are Google's products and remain subject to their own licenses and terms.
