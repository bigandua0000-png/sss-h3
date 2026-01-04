#include "json.hpp"

#include "cgi.h"

int main() {
	CGI cgi;

	const std::string& user = auth(cgi);

	const std::string& fname = cgi.query["name"];

	if (fname.find("/") != std::string::npos) {
		cgi.text_response("Invalid filename '" + fname + "'", 400);
	}

	std::ifstream fuser("/opt/user/" + user);

	if (!fuser.is_open()) {
		cgi.text_response("User not found", 400);
	}

	std::string file; fuser >> file;
	nlohmann::json data = nlohmann::json::array();
	while (fuser >> file) {
		data.push_back(file);
	}

	std::cout << data.dump() << "\r\n";
}
