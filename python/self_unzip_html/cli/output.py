from argparse import ArgumentParser
import base64
import os
import sys
import struct
# local
from . import Subcommand
from ..page_builder import Compression, Encoding, CLICKFIX_TEMPLATE
from ..util import print_info

def register_output_argument_parser(ap: ArgumentParser, subcommand: Subcommand):
    if subcommand != Subcommand.SERVE:
        ap.add_argument("-i", "--input", metavar="INPUT_FILE", required=True, help="the file to encode. Use '-' to read from standard input")

    ap_output = ap.add_argument_group("Output Options")
    if subcommand != Subcommand.SERVE:
        ap_output.add_argument("-o", "--output", help="the location to write the output to. If not specified stdout will be used instead")
        ap_output.add_argument("-O", "--open", action="store_true", help="if writing output to a file, try to immediately open the file in the default web browser afterwards")

    ap_output.add_argument("-c", "--compression", default="auto", choices=["auto", "none", "gzip"], help="how to compress the contents (default: auto)")
    ap_output.add_argument("-e", "--encoding", default="auto", choices=["auto", "base64", "ascii85", "hex"], help="how to encode the binary data  (default: auto). base64 may not work for large contents (>65kB) due to different browser limitations")
    ap_output.add_argument("--console-log", action="store_true", help="insert debug statements to see the output of the individual steps")


def read_input_file(args) -> tuple[bytes,str]:
    """
    Returns file contents and file name as a tuple
    """
    try:
        if getattr(args, "clickfix", None):
            with open(CLICKFIX_TEMPLATE, "rb") as f:
                clickfix_html = f.read().decode()
            # Base64 encode the command for slight additional obfuscation and throw in some dots to break automatic base64 detection
            clickfix_command_encoded = base64.b64encode(args.clickfix.encode()).decode()
            clickfix_command_encoded = '.'.join(clickfix_command_encoded[i:i+15] for i in range(0, len(clickfix_command_encoded), 15))

            clickfix_html = clickfix_html.replace("xPAYLOAD_ENCODEDx", clickfix_command_encoded)
            clickfix_html_bytes = clickfix_html.encode()
            if args.input:
                with open(args.input, "rb") as f:
                    file_download_bytes = f.read()
                # Encode the same way as in javascript
                packed_clickfix_data = struct.pack("<I", len(clickfix_html_bytes)) + clickfix_html_bytes + file_download_bytes
                return packed_clickfix_data, os.path.basename(args.input)
            else:
                return clickfix_html_bytes, ""
        elif args.input == "-":
            # Read the buffer to get data as binary
            return (sys.stdin.buffer.read(), "stdin.txt")
        else:
            file_name = os.path.basename(args.input)
            with open(args.input, "rb") as f:
                return (f.read(), file_name)
    except Exception as ex:
        print(f"[!] Failed to load input file '{args.input}'. Cause: {ex}")
        exit(1)


def write_output_file(args, html_page: str) -> None:
    if args.output:
        with open(args.output, "w") as f:
            f.write(html_page)

        if args.open:
            url = f"file://{os.path.realpath(args.output)}"
            if args.password:
                url += f"#{args.password}"
            print_info(f"Opening {url} in webbrowser")
            import webbrowser
            webbrowser.open(url)
    else:
        print(html_page)
        if args.open:
            print_info("Ignoring -O/--open since the output is stdout")


def get_compression_list(args) -> list[Compression]:
    if args.compression == "auto":
        return [Compression.GZIP, Compression.NONE]
    else:
        return [Compression(x) for x in args.compression.lower().split(",")]


def get_encoding_list(args) -> list[Encoding]:
    if args.encoding == "auto":
        # Hex is never much shorter than base64 (both have short stagers), so for performance reasons we just always ignore it in favor of base64
        return [Encoding.BASE64, Encoding.ASCII85]
    else:
        return [Encoding(x) for x in args.encoding.lower().split(",")]

