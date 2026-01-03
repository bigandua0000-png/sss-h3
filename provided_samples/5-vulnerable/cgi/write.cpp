#include <vector>
#include <filesystem>

#include "cgi.h"

int main() {
	std::filesystem::create_directory("/var/www/data");
	CGI cgi;

	const std::string& user = auth(cgi);
	const std::string& fname = cgi.query["name"];

	if (fname.find("/") != std::string::npos) {
		cgi.text_response("Invalid filename '" + fname + "'", 400);
	}

	std::fstream fuser("/opt/user/" + user, std::ios::out | std::ios::app | std::ios::in);

	if (!fuser.is_open()) {
		cgi.text_response("User not found", 400);
	}

	std::ios::openmode mode = std::ios::out | std::ios::noreplace;

	std::ofstream out("/var/www/data/" + fname, mode);
	if (!out.is_open()) {
		cgi.text_response("Id already taken", 400);
	}

	std::vector<char> data(8192);
	std::cin.read(data.data(), data.size());
	auto size = std::cin.gcount();
	if (!std::cin.eof()) {
		cgi.text_response("Input too big", 400);
	}
	
	out.write(data.data(), size);
	out.close();

	fuser.clear();
	fuser << fname << std::endl;
	fuser.close();

	std::cout << "\r\nSuccess";
}
