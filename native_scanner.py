#!/usr/bin/env python3
"""Native physical-scanner dialog used by Lending Pro Freeware on macOS."""

import json
import os
import sys
import traceback


def _write_result(path, payload):
    temporary = f"{path}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    os.replace(temporary, path)


def run_macos_scanner(result_path, output_directory):
    import AppKit
    import Foundation
    import Quartz
    import objc

    os.makedirs(output_directory, exist_ok=True)

    class ScannerController(
        Foundation.NSObject,
        protocols=[
            objc.protocolNamed("NSApplicationDelegate"),
            objc.protocolNamed("NSWindowDelegate"),
            objc.protocolNamed("IKDeviceBrowserViewDelegate"),
            objc.protocolNamed("IKScannerDeviceViewDelegate"),
        ],
    ):
        def initWithResultPath_outputDirectory_(self, destination, scans_directory):
            self = objc.super(ScannerController, self).init()
            if self is None:
                return None
            self.result_path = destination
            self.output_directory = scans_directory
            self.scanned_paths = []
            self.finished = False
            self.window = None
            self.status = None
            self.finish_button = None
            self.browser_view = None
            self.scanner_view = None
            return self

        def applicationDidFinishLaunching_(self, _notification):
            window_rect = AppKit.NSMakeRect(0, 0, 1040, 700)
            style = (
                AppKit.NSWindowStyleMaskTitled
                | AppKit.NSWindowStyleMaskClosable
                | AppKit.NSWindowStyleMaskResizable
            )
            self.window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                window_rect, style, AppKit.NSBackingStoreBuffered, False
            )
            self.window.setTitle_("Lending Pro — Scan a client document")
            self.window.setMinSize_(AppKit.NSMakeSize(900, 620))
            self.window.setDelegate_(self)
            content = self.window.contentView()

            self.browser_view = Quartz.IKDeviceBrowserView.alloc().initWithFrame_(
                AppKit.NSMakeRect(16, 72, 270, 610)
            )
            self.browser_view.setDisplaysLocalCameras_(False)
            self.browser_view.setDisplaysNetworkCameras_(False)
            self.browser_view.setDisplaysLocalScanners_(True)
            self.browser_view.setDisplaysNetworkScanners_(True)
            self.browser_view.setDelegate_(self)
            content.addSubview_(self.browser_view)

            self.scanner_view = Quartz.IKScannerDeviceView.alloc().initWithFrame_(
                AppKit.NSMakeRect(302, 72, 722, 610)
            )
            self.scanner_view.setDelegate_(self)
            self.scanner_view.setMode_(Quartz.IKScannerDeviceViewDisplayModeAdvanced)
            self.scanner_view.setHasDisplayModeSimple_(True)
            self.scanner_view.setHasDisplayModeAdvanced_(True)
            self.scanner_view.setDisplaysDeviceSelectorControl_(False)
            self.scanner_view.setDisplaysDownloadsDirectoryControl_(False)
            self.scanner_view.setDownloadsDirectory_(
                Foundation.NSURL.fileURLWithPath_(self.output_directory)
            )
            self.scanner_view.setTransferMode_(Quartz.IKScannerDeviceViewTransferModeFileBased)
            self.scanner_view.setDocumentName_("Lending-Pro-Scan")
            self.scanner_view.setOverviewControlLabel_("Preview")
            self.scanner_view.setScanControlLabel_("Scan")
            self.scanner_view.setReviewSimpleScanResults_(True)
            content.addSubview_(self.scanner_view)

            self.status = AppKit.NSTextField.labelWithString_(
                "Select a USB or network scanner, choose 300 dpi and scan."
            )
            self.status.setFrame_(AppKit.NSMakeRect(18, 25, 650, 26))
            content.addSubview_(self.status)

            cancel_button = AppKit.NSButton.buttonWithTitle_target_action_(
                "Cancel", self, "cancelScanning:"
            )
            cancel_button.setFrame_(AppKit.NSMakeRect(760, 18, 110, 36))
            content.addSubview_(cancel_button)

            self.finish_button = AppKit.NSButton.buttonWithTitle_target_action_(
                "Finish & Import", self, "finishScanning:"
            )
            self.finish_button.setFrame_(AppKit.NSMakeRect(880, 18, 145, 36))
            self.finish_button.setEnabled_(False)
            content.addSubview_(self.finish_button)

            self.window.center()
            self.window.makeKeyAndOrderFront_(None)
            AppKit.NSApp.activateIgnoringOtherApps_(True)

        def deviceBrowserView_selectionDidChange_(self, browser, device):
            selected = device or browser.selectedDevice()
            self.scanner_view.setScannerDevice_(selected)
            if selected is not None:
                self.status.setStringValue_(
                    f"Scanner selected: {selected.name()}. Place the document and click Scan."
                )

        def deviceBrowserView_didEncounterError_(self, _browser, error):
            self.status.setStringValue_(f"Scanner error: {error.localizedDescription()}")

        def scannerDeviceView_didScanToURL_fileData_error_(self, _view, url, data, error):
            if error is not None:
                self.status.setStringValue_(f"Scan failed: {error.localizedDescription()}")
                return
            path = str(url.path()) if url is not None else ""
            if not path and data is not None:
                path = os.path.join(
                    self.output_directory, f"Lending-Pro-Scan-{len(self.scanned_paths) + 1}.tiff"
                )
                with open(path, "wb") as scan_file:
                    scan_file.write(bytes(data))
            if path and os.path.isfile(path) and path not in self.scanned_paths:
                self.scanned_paths.append(path)
            self.status.setStringValue_(
                f"{len(self.scanned_paths)} scan(s) ready. Scan another page or finish the import."
            )
            self.finish_button.setEnabled_(bool(self.scanned_paths))

        def scannerDeviceView_didEncounterError_(self, _view, error):
            self.status.setStringValue_(f"Scan failed: {error.localizedDescription()}")

        def finishScanning_(self, _sender):
            if not self.scanned_paths:
                return
            self._complete({"success": True, "files": self.scanned_paths})

        def cancelScanning_(self, _sender):
            self._complete({"success": False, "cancelled": True, "files": []})

        def windowWillClose_(self, _notification):
            if not self.finished:
                self._complete({"success": False, "cancelled": True, "files": []})

        @objc.python_method
        def _complete(self, payload):
            if self.finished:
                return
            self.finished = True
            _write_result(self.result_path, payload)
            AppKit.NSApp.terminate_(None)

    application = AppKit.NSApplication.sharedApplication()
    application.setActivationPolicy_(AppKit.NSApplicationActivationPolicyRegular)
    controller = ScannerController.alloc().initWithResultPath_outputDirectory_(
        result_path, output_directory
    )
    application.setDelegate_(controller)
    application.run()


def main(args=None):
    args = sys.argv[1:] if args is None else args
    if len(args) != 2:
        raise SystemExit("Usage: native_scanner.py RESULT_JSON OUTPUT_DIRECTORY")
    result_path, output_directory = map(os.path.abspath, args)
    try:
        if sys.platform != "darwin":
            _write_result(result_path, {"success": False, "error": "macOS scanner helper required."})
            return
        run_macos_scanner(result_path, output_directory)
    except Exception:
        _write_result(
            result_path,
            {"success": False, "error": "The native scanner window could not be opened."},
        )
        traceback.print_exc(file=sys.stderr)


if __name__ == "__main__":
    main()
