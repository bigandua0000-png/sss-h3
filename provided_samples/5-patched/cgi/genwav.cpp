#include <unistd.h>

#include <cmath>
#include <cstdint>

#include "audio_file.hpp"
#include "cgi.h"
#include "json.hpp"

using json = nlohmann::json;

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
		double a = (pos - start);
		double b = a * frequency;
        double c = b / samples;
		double d = c + offset;
		double x = 2 * M_PI * d;
		return amplitude * std::sin(x) * INT16_MAX;
	}
};

void from_json(const json& j, Wave& w) {
	j.at("start").get_to(w.start);
	j.at("end").get_to(w.end);
	j.at("frequency").get_to(w.frequency);
	j.at("amplitude").get_to(w.amplitude);
	j.at("offset").get_to(w.offset);
}

#define MAX_SIZE 1024 * 1024
int16_t data[MAX_SIZE];

int main(int argc, char* argv[]) {
	CGI cgi;
	sandbox();

	const std::string& id = cgi.query["id"];

	if (id.find("/") != std::string::npos) {
		cgi.text_response("Invalid ID: '" + id + "'", 400);
	}

	json j;

	if (id == "-") {
		std::cin >> j;
	} else {
		std::ifstream f("/var/www/data/" + id);

		if (!f.is_open()) {
			cgi.text_response("ID not found: '" + id + "'", 400);
		}

		f >> j;
		f.close();
	}

	float duration = j["length"];
	float samples = j["hertz"];
	std::vector<Wave> waves = j["data"];
	json metadata = j["metadata"];

	float length = duration * samples;

	if (length < 0 || length > MAX_SIZE || !std::isfinite(length)) {
		cgi.text_response("audio too long", 400);
	}

	for (const auto wave : waves) {
		if (wave.start >= MAX_SIZE || wave.end > MAX_SIZE || wave.start >= wave.end) {
			cgi.text_response("invalid wave range", 400);
		}
		for (size_t i = wave.start; i < wave.end; ++i) {
			if (i >= MAX_SIZE) break;

			data[i] += wave.eval(i, samples);
		}
	}

	size_t sample_count = (size_t)length;
	if (sample_count > MAX_SIZE) {
		sample_count = MAX_SIZE;
	}

	int16_t* ptr = (int16_t*)malloc(sizeof(data));
	if (!ptr) {
		cgi.text_response("malloc", 500);
	}
	std::cout << "Content-Type: audio/wav\r\n\r\n";

	AudioFile<int16_t> file;
	file.setSampleRate(samples);
	file.setNumChannels(1);

	memcpy(ptr, data, sizeof(data));
	file.samples[0] = std::vector(ptr, ptr + sample_count);
	free(ptr);

	file.save(std::cout, AudioFileFormat::Wave);
}
