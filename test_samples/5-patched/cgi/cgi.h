#include <assert.h>
#include <grp.h>
#include <sys/resource.h>
#include <unistd.h>

#include <cstring>
#include <iostream>
#include <map>
#include <string>

#include <fstream>
#include <iomanip>
#include <openssl/hmac.h>
#include <openssl/evp.h>

class CGI {
   public:
	std::map<std::string, std::string> query;
	std::map<std::string, std::string> cookies;

	CGI() {
		parse_query();
		parse_cookies();
	}

	void text_response(const std::string &text, int status = 200) const {
		std::cout << "Status: " << status << "\r\nContent-Type: text/plain\r\n\r\n" << text;
		exit(0);
	}

   private:
	void parse_query() {
		char *query_string = getenv("QUERY_STRING");
		if (!query_string) {
			return;
		}

		char *next;
		char *saveptr, *value;
		while ((next = strtok_r(query_string, "&", &saveptr))) {
			char *key = strtok_r(next, "=", &value);
			query[key] = value ? value : "";
			query_string = NULL;
		}
	}

	void parse_cookies() {
		char *cookie_string = getenv("HTTP_COOKIE");
		if (!cookie_string) {
			return;
		}
		
		char *next;
		char *saveptr, *value;
		while ((next = strtok_r(cookie_string, ";", &saveptr))) {
			while (*next && *next == ' ')
				++next;
			std::string key = strtok_r(next, "=", &value);
			while (key.size() > 0 && key.back() == ' ')
				key.pop_back();

			if (!value) {
				cookies[key] = "";
				cookie_string = NULL;
				continue;
			}

			while (*value && *value == ' ')
				++value;
			std::string val = value;
			while (val.size() > 0 && val.back() == ' ')
				val.pop_back();

			cookies[key] = val;
			cookie_string = NULL;
		}
	}
};

inline void sandbox() {
	if (!getenv("SANDBOX")) {
		return;
	}

	uid_t uid;
	FILE *rand = fopen("/dev/urandom", "r");
	fread(&uid, sizeof(uid), 1, rand);
	fclose(rand);

	assert(setgroups(0, NULL) == 0);
	assert(setresgid(uid, uid, uid) == 0);
	assert(setresuid(uid, uid, uid) == 0);

	struct rlimit proc_lim = {
		.rlim_cur = 50,
		.rlim_max = 50,
	};
	setrlimit(RLIMIT_NPROC, &proc_lim);
	struct rlimit cpu_lim = {
		.rlim_cur = 10,
		.rlim_max = 10,
	};
	setrlimit(RLIMIT_CPU, &cpu_lim);
}

inline std::string get_secret() {
	{
		std::ofstream fsecret("/opt/secret", std::ios::noreplace);
		if (fsecret.is_open()) {
			fsecret.close();
			uid_t real, effective, saved;
			getresuid(&real, &effective, &saved);
			setresuid(effective, effective, effective);
			system("head -c 32 /dev/random | xxd -p -c 32 > /opt/secret");
			setresuid(real, effective, saved);
		}
	}

	std::ifstream fsecret("/opt/secret");
	std::string secret; fsecret >> secret;
	fsecret.close();

	return secret;
}

inline const std::string& auth(const CGI& cgi) {
	if (cgi.cookies.count("user") == 0 || cgi.cookies.count("auth") == 0) {
		cgi.text_response("Not logged in", 400);
	}
	
	const std::string& user = cgi.cookies.at("user");

	if (user.find("/") != std::string::npos) {
		cgi.text_response("Invalid user '" + user + "'", 400);
	}

	std::string secret = get_secret();

    unsigned char* result;
    unsigned int result_len = -1;

    result = HMAC(
        EVP_sha256(),
        secret.data(), secret.size(),
        (const unsigned char *)user.data(), user.size(),
        nullptr,
        &result_len
    );

	if (result == nullptr) {
		cgi.text_response("Failed to compute auth token", 500);
	}

	std::ostringstream expected;
	expected << std::hex << std::setw(2) << std::setfill('0');
    for (size_t i = 0; i < result_len; ++i) {
		expected << (int)result[i];
    }

	if (expected.str() != cgi.cookies.at("auth")) {
		cgi.text_response("Not authenticated", 400);
	}

	return user;
}
