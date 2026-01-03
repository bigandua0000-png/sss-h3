#include <unistd.h>
#include <cstdint>
#include <iostream>
#include <fstream>
#include <vector>
#include <cmath>
#include <cstring>
#include <stdexcept>

#include "audio_file.hpp"
#include "cgi.h"
#include "json.hpp"

using json = nlohmann::json;

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

struct Wave {
	// start position of wave in samples
	size_t start;
	// end position of wave in samples
	size_t end;
	// period in samples
	size_t frequency;
	double amplitude;
	double offset;

	int16_t eval(size_t pos, float samples) const {
		double a = static_cast<double>(pos - start);
		double b = a * static_cast<double>(frequency);
        double c = b / static_cast<double>(samples);
		double d = c + offset;
		double x = 2 * M_PI * d;
		return static_cast<int16_t>(amplitude * std::sin(x) * INT16_MAX);
	}
};

void from_json(const json& j, Wave& w) {
	j.at("start").get_to(w.start);
	j.at("end").get_to(w.end);
	j.at("frequency").get_to(w.frequency);
	j.at("amplitude").get_to(w.amplitude);
	j.at("offset").get_to(w.offset);
}

#define MAX_SIZE (1024 * 1024)
static int16_t data[MAX_SIZE] = {0};

int main(int argc, char* argv[]) {
	try {
		CGI cgi;
		sandbox();

		const std::string& id = cgi.query["id"];

		if (id.find("/") != std::string::npos || id.find("..") != std::string::npos) {
			cgi.text_response("Invalid ID: '" + id + "'", 400);
			return 1;
		}

		json j;

		if (id == "-") {
			std::cin >> j;
		} else {
			std::string safe_path = "/var/www/data/" + id;
			if (safe_path.find("/../") != std::string::npos) {
				cgi.text_response("Invalid path", 400);
				return 1;
			}
			
			std::ifstream f(safe_path);
			if (!f.is_open()) {
				cgi.text_response("ID not found: '" + id + "'", 404);
				return 1;
			}

			f >> j;
			f.close();
		}

		if (!j.contains("length") || !j.contains("hertz") || !j.contains("data")) {
			cgi.text_response("Invalid JSON structure", 400);
			return 1;
		}

		float duration = j["length"];
		float samples = j["hertz"];
		std::vector<Wave> waves = j["data"];
		json metadata = j["metadata"];

		if (duration <= 0 || samples <= 0) {
			cgi.text_response("Invalid duration or sample rate", 400);
			return 1;
		}

		float length = duration * samples;

		if (length > MAX_SIZE || length <= 0) {
			cgi.text_response("audio too long or invalid length", 400);
			return 1;
		}

		size_t sample_count = static_cast<size_t>(length);
		if (sample_count > MAX_SIZE) {
			cgi.text_response("audio too long", 400);
			return 1;
		}

		// Clear the data array
		std::memset(data, 0, sizeof(data));

		for (const auto& wave : waves) {
			if (wave.start > wave.end || wave.end > sample_count) {
				continue;
			}
			
			for (size_t i = wave.start; i < wave.end && i < sample_count; ++i) {
				int16_t sample_val = wave.eval(i, samples);
				// Check for potential integer overflow in addition
				int32_t sum = static_cast<int32_t>(data[i]) + static_cast<int32_t>(sample_val);
				if (sum > INT16_MAX) {
					data[i] = INT16_MAX;
				} else if (sum < INT16_MIN) {
					data[i] = INT16_MIN;
				} else {
					data[i] = static_cast<int16_t>(sum);
				}
			}
		}

		std::cout << "Content-Type: audio/wav\r\n\r\n";

		AudioFile<int16_t> file;
		file.setSampleRate(static_cast<uint32_t>(samples));
		file.setNumChannels(1);

		// Create vector with exact size to avoid buffer overflows
		std::vector<int16_t> audio_data(sample_count);
		for (size_t i = 0; i < sample_count; ++i) {
			audio_data[i] = data[i];
		}
		file.samples.push_back(audio_data);

		file.save(std::cout, AudioFileFormat::Wave);

	} catch (const std::exception& e) {
		std::cerr << "Content-Type: text/plain\r\n\r\nError: " << e.what() << std::endl;
		return 1;
	}

	return 0;
}
