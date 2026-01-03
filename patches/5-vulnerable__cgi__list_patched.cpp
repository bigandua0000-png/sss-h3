#include <fstream>
#include <iostream>
#include <string>
#include "json.hpp"
#include "cgi.h"

int main() {
    CGI cgi;

    const std::string& user = auth(cgi);
    if (user.empty() || user.find('/') != std::string::npos || user.find("..") != std::string::npos) {
        cgi.text_response("Invalid user", 400);
        return 0;
    }

    const std::string& fname = cgi.query["name"];
    if (fname.find('/') != std::string::npos || fname.find("..") != std::string::npos) {
        cgi.text_response("Invalid filename '" + fname + "'", 400);
        return 0;
    }

    std::string user_path = "/opt/user/" + user;
    if (user_path.find("..") != std::string::npos) {
        cgi.text_response("Invalid path", 400);
        return 0;
    }

    std::ifstream fuser(user_path.c_str());
    if (!fuser.is_open()) {
        cgi.text_response("User not found", 400);
        return 0;
    }

    nlohmann::json data = nlohmann::json::array();
    std::string file;
    while (fuser >> file) {
        if (file.find('/') == std::string::npos && file.find("..") == std::string::npos) {
            data.push_back(file);
        }
    }

    std::cout << data.dump() << "\r\n";
    return 0;
}
