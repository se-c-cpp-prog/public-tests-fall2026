#!/usr/bin/env python3

import sys
import os

import testbuild

import Utils

from pathlib import Path
from dataclasses import dataclass
from typing import Iterable, List, Optional

__TARGET_NAME = "ImageConverter"
__CATEGORIES_TO_ENVIROMENT_MAPPER = {
	"basic": "BASIC",
	"real": "REAL",
	"bad": "BAD",
	"neg": "NEG"
}

__BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "testdata", "image_converter")
__INPUT_DIR = os.path.join(__BASE_DIR, "input")
__OUTPUT_DIR = os.path.join(__BASE_DIR, "output")
__REFERENCE_DIR = os.path.join(__BASE_DIR, "reference")
__NEG_INPUT_DIR = os.path.join(__BASE_DIR, "neg_input")

__ERROR_SUCCESS = 0
__ERROR_CANNOT_OPEN_FILE = 1
__ERROR_OUT_OF_MEMORY = 2
__ERROR_DATA_INVALID = 3
__ERROR_ARGUMENTS_INVALID = 4

@dataclass
class TestData:
	name: str
	input_filename: Path
	output_filename: Path
	reference_filename: Path
	timeout: float = 1.0

@dataclass
class NegTestData:
	name: str
	args: List[str]
	returncode: int

class __Expected(testbuild.Expected):
	def __init__(self, output_filename: Path, reference_filename: Path) -> None:
		super().__init__()

		self.__output_filename = output_filename
		self.__reference_filename = reference_filename

	def test(self, run: testbuild.Run, runned: testbuild.Runned) -> None | bool | str | testbuild.Verdict:
		__OFFSET_TO_SHOW__ = 16

		# Check output file existing.
		if not os.path.exists(self.__output_filename):
			return testbuild.Verdict(
				testbuild.VerdictCode.EXPECTATION,
				f"file not found: {self.__output_filename}"
			)

		# Read files.
		output = open(self.__output_filename, "rb").read()
		reference = open(self.__reference_filename, "rb").read()

		# Get size.
		is_reference_bigger : Optional[bool] = None
		lr = len(reference)
		lo = len(output)
		if lr > lo:
			is_reference_bigger = True
		elif lr < lo:
			is_reference_bigger = False

		# Assert.
		n = min(lr, lo)
		for i in range(n):
			if output[i] == reference[i]:
				continue

			what_extended = (f"   Comparing '{self.__output_filename}' and '{self.__reference_filename}'",)
			what_extended += (f"   . . . <truncated {i} same bytes> . . .",)

			for j in range(i, min(i + __OFFSET_TO_SHOW__, n)):
				what_extended += ("   %08X: %02X %02X" % (j, output[j], reference[j]),)

			if min(i + __OFFSET_TO_SHOW__, n) - i == __OFFSET_TO_SHOW__:
				what_extended += (f"   . . . <and so on...> . . .",)

			if not is_reference_bigger is None:
				what_extended += (f"   File '{self.__reference_filename if is_reference_bigger else self.__output_filename}' is bigger, than '{self.__reference_filename if not is_reference_bigger else self.__output_filename}'",)

			return testbuild.Verdict(testbuild.VerdictCode.EXPECTATION, "wrong image converting", what_extended)

		# Check size.
		if not is_reference_bigger is None:
			return testbuild.Verdict(testbuild.VerdictCode.EXPECTATION, f"wrong output file size: {len(output)} vs. {len(reference)}")

		return testbuild.OK

def __input_file(basename: str) -> Path:
	return Path(os.path.join(__INPUT_DIR, f"{basename}.png"))

def __output_file(basename: str) -> Path:
	return Path(os.path.join(__OUTPUT_DIR, f"{basename}.pnm"))

def __reference_file(basename: str) -> Path:
	return Path(os.path.join(__REFERENCE_DIR), f"{basename}.pnm")

def __bad_file(basename: str) -> Path:
	return Path(os.path.join(__NEG_INPUT_DIR, f"{basename}.png"))

def __get_basic_tests() -> Iterable[TestData]:
	tests: List[TestData] = []

	for name in [
		"Grayscale 2x2", "RGB 1x1", "RGB 2x2", "Gray all black", "RGB all white", "Palette all gray",
		"Palette 256", "Palette with TRNs", "Multiple IDAT", "RGB with TRNs", "RGB with many chunks",
		"Gray with filters", "Wide image", "Tall image", "Gray with PLTE"
	]:
		basename = name.replace(" ", "_").lower()

		input_filename = __input_file(basename)
		output_filename = __output_file(basename)
		reference_filename = __reference_file(basename)

		tests.append(TestData(
			name, input_filename, output_filename, reference_filename
		))

	return tests

def __get_real_tests() -> Iterable[TestData]:
	tests: List[TestData] = []

	for name, basename, timeout in [
		("Still valid file", "valid_image", 1.0),
		("H", "H", 1.0),
		("Berries on a fake transparent background", "berries", 2.0),
		("Kobayashi and 'Nano Machines, son!'", "nano_machines", 2.0),
		("Winx girls blacked", "black_white_winx", 2.0),
		("Tree and sky", "black_white_tree", 3.0),
		("Stonks!!!", "stonks", 3.0),
		("PNG Anime", "anime_girl", 4.0),
		("Ponasenkov with gun", "ponasenkov", 4.0),
		("THE BIG IMAGE OF SIAMESE CAT", "siamese_cat", 10.0)
	]:
		input_filename = __input_file(basename)
		output_filename = __output_file(basename)
		reference_filename = __reference_file(basename)
		
		tests.append(TestData(
			name, input_filename, output_filename, reference_filename, timeout
		))

	return tests

def __get_neg_tests() -> Iterable[NegTestData]:
	tests: List[NegTestData] = []

	tests.append(NegTestData(
		"No input file", ["not_existed.png", "output.pnm"], __ERROR_CANNOT_OPEN_FILE
	))

	tests.append(NegTestData(
		"Can't write to output file", [str(__input_file("anime_girl")), os.path.join(__BASE_DIR, "non_existing_directory", "output.pnm")], __ERROR_CANNOT_OPEN_FILE
	))

	tests.append(NegTestData(
		"No arguments provided", [], __ERROR_ARGUMENTS_INVALID
	))

	tests.append(NegTestData(
		"Only 1 argument provided", [str(__input_file("anime_girl"))], __ERROR_ARGUMENTS_INVALID
	))

	return tests

def __get_bad_tests() -> Iterable[NegTestData]:
	tests: List[NegTestData] = []

	output_filename = __output_file("output")

	def __make_test(name: str):
		basename = name.replace(" ", "_").lower()
		
		input_filename = __bad_file(basename)

		tests.append(NegTestData(
			name, [str(input_filename), str(output_filename)], __ERROR_DATA_INVALID
		))

	for name in [
			"Empty", "Not PNG", "Bad signature", "Bad CRC", "Truncated", "Missing IHDR",
			"Missing IDAT", "Missing IEND", "Grayscale 16bit", "TrueColor 16bit",
			"Grayscale 1bit", "Grayscale 4bit", "TrueColor Alpha", "Grayscale Alpha", "Interlaced",
			"Zero Width", "Zero Height", "Indexed no PLTE", "Invalid chunk names"
		]:
			__make_test(name)

	for i in range(1, 4):
		__make_test(f"Invalid chunk names {i}")

	return tests

def __get_tester() -> testbuild.Tester:
	tester = testbuild.Tester(__TARGET_NAME, coefficients = Utils.get_coefficients(__TARGET_NAME, __CATEGORIES_TO_ENVIROMENT_MAPPER))

	for tests, group in [
		(__get_neg_tests(), "neg"),
		(__get_bad_tests(), "bad")
	]:
		with tester.group(group, categories = [group]) as g:
			for test in tests:
				with g.test(test.name) as t:
					t.args = test.args
					t.returncode = test.returncode

	for tests, group in [
		(__get_basic_tests(), "basic"),
		(__get_real_tests(), "real")
	]:
		with tester.group(group, categories = [group]) as g:
			for test in tests:
				with g.test(test.name) as t:
					with t.before_test() as before:
						before.remove_file(test.output_filename)

					t.args = [str(test.input_filename), str(test.output_filename)]
					t.timeout = test.timeout
					t.expected = __Expected(test.output_filename, test.reference_filename)
					t.returncode = __ERROR_SUCCESS

	return tester

def __main() -> int:
	argument_parser = Utils.get_argument_parser()
	args = argument_parser.parse_args()

	tester = __get_tester()
	report = tester.run(args.program, timeout_factor = args.timeout_factor)

	results_path = args.github_actions_export_only_score_to
	if results_path and len(report.coefficients) != 0:
		with open(results_path, mode = "w", encoding = "UTF-8") as file:
			file.write(f"{report.score}\n")

	return report.exit_code

if __name__ == "__main__":
	sys.exit(__main())
